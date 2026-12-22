# Documentación técnica: ang Widgets para Windows 11

Referencia técnica completa de `ang_widgets.py` y su flujo de empaquetado mediante `crear_app.bat`. Este documento cubre la arquitectura interna, las primitivas de renderizado, la integración con la API de Windows, la gestión de imágenes y recursos, el esquema de persistencia, el presupuesto de memoria, las limitaciones conocidas, las garantías de privacidad, los pasos de desinstalación y la guía de extensión.

## 1. Visión general y stack tecnológico

**ang Widgets** es una aplicación local de escritorio para Windows 11 escrita en un único módulo de Python (`ang_widgets.py`) sobre Qt 6 (`PyQt6`). Utiliza un modelo de **ventanas flotantes sin marco** (*frameless top-level widgets*) con paneles de cristal traslúcido, una estética minimalista de matriz de puntos y un panel de control central residente en la bandeja del sistema.

| Componente | Tecnología / API | Propósito técnico |
| :--- | :--- | :--- |
| Runtime | Python 3.10+ (probado en 3.13) | Bucle de eventos, gestión de estado y persistencia |
| Interfaz y renderizado 2D | `PyQt6` (`QtCore`, `QtGui`, `QtWidgets`) | Ventanas traslúcidas, `QPainter`, decodificación de imágenes y bandeja del sistema |
| Métricas del sistema | `ctypes` (`kernel32.dll`) | Lectura directa de RAM (`GlobalMemoryStatusEx`) y batería (`GetSystemPowerStatus`) |
| Autoarranque | `winreg` (`HKCU\...\Run`) | Entrada de inicio opcional para el usuario actual de Windows |
| Configuración | `json`, `os`, `uuid` | Serialización declarativa de la escena con escrituras atómicas |
| Empaquetado | `PyInstaller` (`--onefile`, `--noconsole`) | Ejecutable PE autónomo sin ventana de consola |
| Geometría y tiempo | `math`, `datetime` | Trigonometría polar para el reloj analógico y formateo horario local |

La aplicación **no** importa ningún módulo de red (`socket`, `urllib`, `requests` ni `QtNetwork`), no requiere privilegios de administrador (UAC) y funciona completamente sin conexión.

## 2. Arquitectura del sistema

El código base está organizado en cuatro capas lógicas dentro del mismo archivo fuente:

```text
+-------------------------------------------------------------------+
|                 Capa de control (AngWidgetsHub)                   |
|  - Cabecera con logo y lista          - Inspector desplazable     |
|  - QSystemTrayIcon y ciclo de vida    - Guardado debounce (350 ms)|
+---------------------------+---------------------------------------+
                            | gestiona instancias y estado
                            v
+-------------------------------------------------------------------+
|                 Capa de widgets (AngWidgetBase)                   |
|  WA_TranslucentBackground | FramelessWindowHint | CornerGrip      |
|  +--------------+----------------+-------------+---------+------+ |
|  | DotClock     | AnalogClock    | PhotoWidget | System  | Note | |
|  +------+-------+-------+--------+------+------+----+----+---+--+ |
+---------|---------------|---------------|------|----|--------|----+
          |               |               |      |             |
          v               v               v      v             v
+---------------------------------+ +------------+ +----------------+
| Capa de renderizado e imagen    | | Capa Win32 | | Persistencia   |
| DOT_FONT (5x7) + draw_dot_text  | | ctypes /   | | JSON atomico   |
| QImageReader + QPainter         | | winreg     | | (~/.ang_       |
| fit_size_for_photo              | |            | | widgets_...)   |
+---------------------------------+ +------------+ +----------------+
```

**Principios de diseño principales:**

* **Un único hilo de interfaz (GUI thread):** no se crean hilos secundarios ni subprocesos. Las actualizaciones periódicas dependen de `QTimer` y las consultas a `kernel32.dll` son llamadas síncronas de microsegundos.
* **Estado acoplado a las instancias:** cada widget posee sus propiedades y expone `to_dict()` para serializarse, evitando duplicar modelos de estado.
* **Renderizado procedural:** la tipografía punteada, los paneles de cristal, la trama de puntos y la geometría del reloj analógico se dibujan directamente en `paintEvent` usando `QPainter`, eliminando dependencias de fuentes externas o SVG.

## 3. Especificación de módulos y API interna

### 3.1 Constantes globales y resolución de recursos

| Constante | Valor | Propósito |
| :--- | :--- | :--- |
| `APP_NAME` | `"angWidgets"` | Nombre del valor de registro para el autoarranque |
| `LEGACY_APP_NAME` | `"NothingWidgets"` | Nombre anterior en el registro que se limpia automáticamente al alternar el autoarranque |
| `CONFIG_PATH` | `os.path.join(expanduser("~"), ".ang_widgets_config.json")` | Ruta principal del archivo de configuración |
| `LEGACY_CONFIG_PATH` | `os.path.join(expanduser("~"), ".nothing_widgets_config.json")` | Ruta heredada utilizada para la migración automática |
| `ACCENT_RED` | `QColor("#D71921")` | Color de acento para glifos, manecillas, alertas y tirador de tamaño |
| `MAX_IMAGE_DIM` | `1600` | Longitud máxima (px) del lado largo al decodificar fotos |
| `MIN_WIDGET_W` / `MIN_WIDGET_H` | `130` / `100` | Dimensiones mínimas permitidas por widget |
| `PHOTO_PRESETS` | `(260x260, 420x420, 600x420, 780x440)` | Botones de tamaño rápido en el inspector de fotos |
| `FILL_MODE_KEYS` | `["cover", "contain", "stretch"]` | Claves internas mapeadas por índice al selector de ajuste |

**`resource_path(filename)`** resuelve rutas mediante `sys._MEIPASS` (el directorio temporal donde PyInstaller extrae los recursos añadidos con `--add-data`) cuando se ejecuta compilado, o recurre al directorio que contiene `ang_widgets.py` en modo script. Esto permite que `logo.ico` y `logo.png` funcionen sin cambios en ambos modos.

### 3.2 Motor tipográfico Dot-Matrix (`DOT_FONT` y `draw_dot_text`)

`DOT_FONT` es un diccionario de 40 glifos en mapa de bits de 7 filas de altura (`0-9`, `A-Z`, `:`, `.`, `%` y espacio). Los caracteres alfanuméricos y `%` usan una matriz `5x7`; `:` y `.` usan `2x7`; el espacio usa `3x7`. Cualquier carácter no soportado se sustituye por `" "`.

Dada una cadena y un `QRectF` destino, `draw_dot_text` calcula:

$$C_{\text{total}} = \sum_{i=1}^{n} w_i + \max(0, n - 1)$$

$$\text{cell} = \min\left(\frac{W_{\text{rect}}}{\max(1, C_{\text{total}})}, \frac{H_{\text{rect}}}{7}\right), \qquad d_{\text{dot}} = 0.72 \cdot \text{cell}$$

donde $w_i$ es el ancho en columnas de cada glifo y se aplica 1 columna de espaciado fijo entre glifos adyacentes. Cada píxel `#` se dibuja como un círculo de diámetro $d_{\text{dot}}$ centrado en su celda. Cuando `show_colon=False`, los glifos `:` se omiten manteniendo su ancho horizontal para evitar saltos visuales durante el parpadeo.

### 3.3 Carga optimizada de imágenes y proporción

**`load_scaled_image(path, max_dim=1600) -> QImage`**

1. Comprueba si el archivo existe; en caso contrario, devuelve un `QImage` nulo.
2. Usa `QImageReader(path)` con `setAutoTransform(True)` para aplicar automáticamente la orientación EXIF (habitual en fotos de móvil).
3. Lee las dimensiones de cabecera mediante `reader.size()`. Si el lado largo supera `max_dim`, establece `reader.setScaledSize(...)` antes de `reader.read()` para que decodificadores como libjpeg reduzcan la imagen durante la lectura en lugar de hacerlo después.
4. Realiza una comprobación de respaldo con `QImage.scaled(..., KeepAspectRatio, SmoothTransformation)` por si el formato o la rotación EXIF aún superan `max_dim`.

**`fit_size_for_photo(img_w, img_h, target_long=480, max_w=1200, max_h=900) -> (int, int)`**
Calcula `(w, h)` preservando la relación `img_w / img_h` con el lado largo igual a `target_long`, acotando cada eje de forma independiente entre `[MIN_WIDGET_W/H, max_w/h]`. Las dimensiones inválidas ($\le 0$) devuelven `(420, 420)`.

### 3.4 Integración nativa con Windows 11 (`ctypes` y `winreg`)

* **`MEMORYSTATUSEX` / `GlobalMemoryStatusEx`:** estructura C alineada con la definición Win32 (`dwLength`, `dwMemoryLoad` como `c_ulong` y siete campos `c_ulonglong`). Es obligatorio asignar `mem.dwLength = ctypes.sizeof(MEMORYSTATUSEX)` antes de la llamada. Utiliza `dwMemoryLoad` (`0..100`).
* **`SYSTEM_POWER_STATUS` / `GetSystemPowerStatus`:** utiliza `ctypes.c_ubyte` para los campos `BYTE` sin signo de Windows (`ACLineStatus`, `BatteryFlag`, `BatteryLifePercent`, `SystemStatusFlag`). Los PCs de escritorio sin batería devuelven `255`; el filtro `0 <= pwr.BatteryLifePercent <= 100` mapea las baterías ausentes o desconocidas a `bat_pct = None`.
* **Registro (`winreg`):** gestiona el valor `angWidgets` (`REG_SZ`) en `HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Run`. En modo compilado (`sys.frozen`), escribe `"{sys.executable}" --minimized`; en modo script, busca `pythonw.exe` junto a `sys.executable` (usando `sys.executable` como respaldo si no existe) y añade `"{script}" --minimized`. Al alternar el autoarranque también se elimina cualquier entrada heredada `NothingWidgets`.

### 3.5 Clase base `AngWidgetBase` y `CornerGrip`

`AngWidgetBase(QWidget)` encapsula el comportamiento común de ventana flotante:

* **Transparencia por píxel:** `WA_TranslucentBackground` solicita composición alfa al Desktop Window Manager (DWM) de Windows 11.
* **Flags de ventana (`apply_window_flags`):**
  * Base: `FramelessWindowHint | Tool` (elimina el marco del sistema, oculta de la barra de tareas y excluye de `Alt + Tab`).
  * `"desktop"`: añade `WindowStaysOnBottomHint`.
  * `"normal"`: orden Z estándar.
  * `"top"`: añade `WindowStaysOnTopHint`.
  * Como `setWindowFlags()` oculta la ventana internamente en Qt, se vuelve a llamar a `self.show()` cuando `show_after` y `visible_state` son verdaderos.
* **Pintado del contenedor (`paint_widget_shell`):**
  * Construye un `QPainterPath` redondeado sobre `QRectF(1, 1, w - 2, h - 2)` con radio efectivo `min(radius, (w - 2) / 2, (h - 2) / 2)`.
  * Relleno de cristal: `alpha_255 = int(bg_alpha * 2.55)` sobre `rgb(14, 15, 18)` (oscuro) o `rgb(244, 244, 246)` (claro). Con `bg_alpha == 0` no se dibuja fondo.
  * Trama punteada: puntos de radio `0.9 px` cada `14 px` con alfa `18/255`, recortados al `QPainterPath`, dibujados solo cuando `show_dot_grid=True` y `alpha_255 > 5`.
  * Borde fino: trazo de `1.1 px` con alfa `55/255` cuando `draw_border` y `show_border` están activos.
* **Arrastre y redimensionado:** el arrastre sigue `_drag_pos` en coordenadas globales durante `mousePressEvent`/`mouseMoveEvent`. El redimensionado usa `CornerGrip(QSizeGrip)` (`20x20 px` en la esquina inferior derecha), mostrando tres puntos sutiles que cambian a `ACCENT_RED` al pasar el ratón. Cuando `locked=True`, el tirador se oculta y el arrastre se desactiva.

### 3.6 Catálogo de widgets (`WIDGET_MAP`)

| Clave | Clase | Tamaño inicial | Temporizador | Comportamiento técnico |
| :--- | :--- | :--- | :--- | :--- |
| `dot_clock` | `DotClockWidget` | `300x145` | `1000 ms` | Hora y fecha en matriz de puntos. Alterna `_tick` para parpadear `:` en `ACCENT_RED`. Soporta formatos de 12h/24h. |
| `analog_clock` | `AnalogClockWidget` | `210x210`, `r=105` | `1000 ms` | Radio de esfera `0.42 * min(w, h)`, 12 marcadores en `0.88r` (las 12 en rojo) y manecillas polares desplazadas `-90 deg`. |
| `photo` | `PhotoWidget` | `420x420` (autoajustado al crear) | Ninguno | Decodifica hasta `1600 px`, soporta `cover`, `contain`, `stretch`, zoom central (`100%..300%`) y escala de grises preservando alfa en PNG mediante `CompositionMode_DestinationIn`. |
| `system` | `SystemStatsWidget` | `280x140` | `2500 ms` | Dos barras de 16 puntos para RAM y batería. Cambia a `ACCENT_RED` cuando RAM >= 80% o batería <= 20%. Muestra `PC AC ON` en equipos de escritorio. |
| `note` | `NoteWidget` | `270x210` | Ninguno | Cabecera fija `NOTAS` para arrastrar y un `QTextEdit` transparente conectado a `schedule_save()`. |

**Encuadre y zoom en `PhotoWidget`:**
El zoom (`100..300`) se aplica directamente en `paintEvent` mapeando los `QRectF` fuente y destino en `painter.drawPixmap(...)` sin generar copias escaladas del pixmap en RAM:

* `cover`: calcula `scale = max(ww / pw, wh / ph) * (zoom / 100)`, recorta la ventana central de origen y rellena todo el marco.
* `contain`: calcula `scale = min(ww / pw, wh / ph) * (zoom / 100)` y centra la imagen completa dentro del marco.
* `stretch`: escala directamente a `(ww * zoom / 100, wh * zoom / 100)` centrado.

### 3.7 Controlador central (`AngWidgetsHub`)

* **Barrera de reentrada (`_updating_ui`):** evita bucles recursivos de señales entre el redimensionado manual en el escritorio (`resizeEvent -> sync_size_if_selected`) y los controles del inspector (`QSlider`/`QSpinBox -> _on_size_changed -> widget.resize`).
* **Bloqueo de proporción (`chk_keep_ratio`):** recalcula el eje opuesto usando `_aspect_ratio = w / max(1, h)` y reacota ambos ejes si alguno alcanza `[MIN_WIDGET_W/H, max_w/h]`.
* **Límites dinámicos de pantalla:** consulta `QApplication.primaryScreen().availableGeometry()` al arrancar para fijar el máximo de los deslizadores (`max(1200, avail.width())` y `max(900, avail.height())`).
* **Guardado diferido (*debounce*):** `self._save_timer` (un solo disparo a `350 ms`) agrupa arrastres, cambios de deslizadores o escritura rápida en una sola escritura en disco.
* **Ciclo de vida en bandeja:** `app.setQuitOnLastWindowClosed(False)` junto con `closeEvent` (`event.ignore(); self.hide()`) mantiene los widgets activos al cerrar el panel. `quit_app()` ejecuta un guardado final síncrono, cierra todos los widgets, oculta el icono de la bandeja y finaliza limpiamente.

## 4. Esquema de persistencia (`.ang_widgets_config.json`)

La configuración se almacena en `%USERPROFILE%\.ang_widgets_config.json` en UTF-8 (indentación de 2 espacios) mediante escrituras atómicas (`.tmp` + `os.replace`).

### Campos comunes

| Campo | Tipo | Rango / Valores | Defecto | Descripción |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `string` | UUID v4 | Generado | Identificador único de la instancia |
| `type` | `string` | Clave en `WIDGET_MAP` | Obligatorio | Clase de widget a instanciar |
| `title` | `string` | Texto | `display_name` | Etiqueta mostrada en la lista del panel |
| `visible` | `bool` | `true` / `false` | `true` | Visibilidad en el escritorio |
| `locked` | `bool` | `true` / `false` | `false` | Bloquea posición y tamaño |
| `layer` | `string` | `desktop`, `normal`, `top` | `"desktop"` | Capa en el orden Z de ventanas |
| `theme` | `string` | `dark`, `light` | `"dark"` | Tema del cristal y color de texto |
| `bg_alpha` | `int` | `0` – `95` | `45` | Porcentaje de opacidad del fondo |
| `show_border` | `bool` | `true` / `false` | `true` | Borde redondeado fino |
| `show_dot_grid` | `bool` | `true` / `false` | `true` | Trama interior de puntos |
| `radius` | `int` | `0` – `220` | `26` (`105` en analógico) | Radio de esquinas en píxeles |
| `x`, `y` | `int` | Coordenadas de pantalla | `100` | Posición superior izquierda |
| `w`, `h` | `int` | `>= 130` / `>= 100` | Variable según tipo | Ancho y alto en píxeles |

### Campos específicos por tipo

| Tipo | Campo | Tipo | Defecto | Descripción |
| :--- | :--- | :--- | :--- | :--- |
| `dot_clock` | `use_12h` | `bool` | `false` | Activa el formato de 12 horas |
| `dot_clock` | `blink_colon` | `bool` | `true` | Parpadeo de `:` (editable desde JSON) |
| `photo` | `image_path` | `string` | `""` | Ruta absoluta al archivo local de imagen |
| `photo` | `grayscale` | `bool` | `false` | Activa el filtro blanco y negro |
| `photo` | `fill_mode` | `string` | `"cover"` | `cover`, `contain` o `stretch` |
| `photo` | `zoom` | `int` | `100` (`100..300`) | Porcentaje de zoom central |
| `note` | `text` | `string` | `""` | Contenido en texto plano |

### Migración y recuperación

Si `.ang_widgets_config.json` no existe pero `.nothing_widgets_config.json` sí, `load_all()` importa la escena anterior y la guarda en `.ang_widgets_config.json`. Si ninguno existe o el archivo está corrupto, inicializa un diseño predeterminado con `dot_clock`, `system` y `analog_clock`.

## 5. Rendimiento y presupuesto de memoria

### 5.1 Consumo de buffers de imagen

La memoria de una imagen descomprimida equivale a `W * H * bytes_por_pixel` (`4 B` en `ARGB32`, `1 B` en `Grayscale8`):

| Escenario | Resolución | Formato | RAM aproximada |
| :--- | :--- | :--- | :--- |
| Foto móvil 12 MP (sin escalar) | `4000 x 3000` | `ARGB32` (4 B) | `48.0 MB` (`45.78 MiB`) |
| Foto 4K UHD (sin escalar) | `3840 x 2160` | `ARGB32` (4 B) | `33.2 MB` (`31.64 MiB`) |
| Foto limitada 4:3 (`MAX_IMAGE_DIM=1600`) | `1600 x 1200` | `ARGB32` (4 B) | `7.68 MB` (`7.32 MiB`) |
| Foto limitada 1:1 (`MAX_IMAGE_DIM=1600`) | `1600 x 1600` | `ARGB32` (4 B) | `10.24 MB` (`9.77 MiB`) |
| Copia B/N sin alfa (JPG) | `1600 x 1200` | `Grayscale8` (1 B) | `1.92 MB` (`1.83 MiB`) |
| Copia B/N con alfa (PNG) | `1600 x 1200` | `ARGB32` (4 B) | `7.68 MB` (`7.32 MiB`) |

Cuando `grayscale=False`, `_render_pixmap` comparte datos internos con `_raw_pixmap` (*copy-on-write* de Qt). Cuando `grayscale=True`, ambos permanecen en memoria para poder desactivar el filtro al instante sin releer del disco.

Cada ventana traslúcida mantiene además una superficie de composición proporcional a `w * h * DPR^2 * 4` bytes. Al `125%` de escalado (`DPR = 1.25`), un widget de `600 x 420` utiliza unos `1.57 MB` para su superficie.

### 5.2 Consumo típico en reposo y medición

Con el panel oculto en la bandeja y entre 3 y 5 widgets estándar (relojes, monitor de sistema, notas), el consumo típico en Windows 11 es de **45–65 MB de RAM**, manteniéndose por debajo de 100 MB con 1 a 4 fotos. Cargar 7 u 8 fotos grandes simultáneamente (en especial PNGs con alfa en blanco y negro) puede acercar o superar los 100 MB. El uso de CPU en reposo es mínimo (`1 Hz` por reloj, `0.4 Hz` en sistema).

Para inspeccionar el consumo real en PowerShell:

```powershell
Get-Process -Name "angWidgets" -ErrorAction SilentlyContinue |
  Select-Object Name, Id,
    @{N="WorkingSet_MB";E={[math]::Round($_.WorkingSet64 / 1MB, 2)}},
    @{N="Private_MB";E={[math]::Round($_.PrivateMemorySize64 / 1MB, 2)}},
    @{N="CPU_s";E={[math]::Round($_.CPU, 2)}}
```

*(Si ejecutas el código fuente sin compilar, sustituye `"angWidgets"` por `"pythonw"`).*

## 6. Empaquetado, iconos y despliegue (`crear_app.bat`)

### Preparación del logo

Coloca `logo.png` en la carpeta del proyecto y genera `logo.ico` (obligatorio para los iconos de ejecutables PE en Windows) desde `cmd`:

```bat
python -m pip install pillow
python -c "from PIL import Image; img = Image.open('logo.png').convert('RGBA'); img.save('logo.ico', sizes=[(16,16),(32,32),(48,48),(64,64),(128,128),(256,256)])"
```

### Fases de compilación en `crear_app.bat`

1. **Detección del intérprete:** comprueba `python` antes que `py` para compatibilidad con instalaciones de Microsoft Store y de `python.org`.
2. **Dependencias:** actualiza `PyQt6` y `pyinstaller` usando `-m pip` (independientemente de si `Scripts` está en `PATH`).
3. **Compilación:** ejecuta PyInstaller con `--noconsole --onefile --clean --name "angWidgets"`, incrustando `logo.ico` y `logo.png` si están presentes.
4. **Creación del acceso directo:** genera `%USERPROFILE%\Desktop\ang Widgets.lnk` apuntando a `dist\angWidgets.exe` y asigna su icono desde el recurso incrustado `0`.

**Notas operativas:**

* Los ejecutables `--onefile` se descomprimen en `%TEMP%\_MEIxxxxxx` al abrirse, tardando entre 5 y 15 segundos en arranque en frío. Elimina `--onefile` para compilar en modo `--onedir` y arrancar en ~1 segundo.
* Cierra siempre la instancia abierta desde la bandeja del sistema antes de recompilar para que Windows permita sobrescribir `dist\angWidgets.exe`.
* Ejecutar `pythonw ang_widgets.py` directamente evita los falsos positivos habituales en Windows Defender o SmartScreen causados por binarios de PyInstaller sin firma digital.

## 7. Guía de extensión (añadir un nuevo widget)

1. Crea una subclase de `AngWidgetBase` con una clave única `widget_type` y un `display_name` por defecto.
2. Dibuja el contenedor llamando a `self.paint_widget_shell(painter)` dentro de `paintEvent`, o añade controles hijos con un `QLayout`.
3. Opcionalmente sobrescribe `to_dict()`, `build_extra_menu(menu)` y `refresh_style()` para propiedades propias, acciones de menú o estilos QSS.
4. Registra la clase en `WIDGET_MAP` y añade un botón de creación en `AngWidgetsHub`.

## 8. Diagnóstico, limitaciones conocidas, privacidad y desinstalación

### Problemas comunes

| Síntoma | Causa probable | Solución |
| :--- | :--- | :--- |
| Falta `dist\angWidgets.exe` tras ejecutar el `.bat` | Fallo de compilación o binario en cuarentena por el antivirus | Ejecutar `crear_app.bat` desde `cmd` para ver el error; revisar el Historial de protección de Seguridad de Windows |
| Artefactos visuales en ventanas traslúcidas | Incompatibilidad del backend gráfico con `WA_TranslucentBackground` | Añadir `os.environ["QT_OPENGL"] = "software"` antes de `QApplication(sys.argv)` |
| No se puede arrastrar un widget con `bg_alpha=0` | En Windows, los píxeles completamente transparentes (`alpha=0`) dejan pasar los clics al escritorio | Arrastrar sobre los trazos visibles (dígitos, agujas, borde) o subir temporalmente `bg_alpha` |
| Al hacer clic dentro de una nota no se mueve | `QTextEdit` captura los eventos de ratón en el área de texto | Arrastrar desde la cabecera `NOTAS` o los márgenes exteriores |
| El acceso directo sigue mostrando el icono anterior | Caché de iconos del Explorador de Windows | Borrar el archivo `.lnk` antiguo del Escritorio antes de volver a ejecutar `crear_app.bat` |

### Limitaciones conocidas

1. **`Win + D` (Mostrar escritorio):** usar `WindowStaysOnBottomHint` evita acoplarse a ventanas internas del shell de Windows (`Progman`/`WorkerW`) mejorando la estabilidad en Windows 11, pero `Win + D` puede minimizar u ocultar temporalmente los widgets.
2. **Sin bloqueo de instancia única:** todavía no existe comprobación con `QLocalServer` o mutex Win32; abrir el ejecutable dos veces inicia dos procesos concurrentes sobre el mismo archivo de configuración.
3. **Desconexión de monitores:** las coordenadas `x` e `y` guardadas aún no se reubican automáticamente dentro del escritorio virtual activo al desconectar una pantalla secundaria.
4. **Retención dual de memoria en escala de grises:** `PhotoWidget` mantiene `_raw_pixmap` y `_render_pixmap` en memoria cuando `grayscale=True` para poder desactivar el filtro al instante.
5. **Opción `blink_colon` no expuesta en UI:** `blink_colon` se guarda y respeta en `DotClockWidget`, pero aún no dispone de casilla en el panel de control.

### Privacidad

* **Cero tráfico de red o telemetría:** la aplicación no incluye código de red ni envía datos al exterior.
* **Sin elevación de privilegios:** funciona íntegramente bajo permisos de usuario estándar.
* **Huella local mínima:** los únicos archivos que escribe son `%USERPROFILE%\.ang_widgets_config.json` (más un `.tmp` transitorio durante escrituras atómicas) y, solo si marcas la casilla de autoarranque, el valor `angWidgets` en `HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Run`.

### Desinstalación

1. Desmarca **Iniciar automaticamente con Windows 11** en el panel de control (o deshabilítalo en **Administrador de tareas → Aplicaciones de arranque**).
2. Haz clic derecho en el icono de **ang Widgets** en la bandeja del sistema y elige **Cerrar aplicacion**.
3. Elimina la carpeta del proyecto (incluyendo `build\`, `dist\` y `angWidgets.spec` si existen).
4. Elimina el acceso directo `ang Widgets.lnk` de tu Escritorio.
5. Elimina `%USERPROFILE%\.ang_widgets_config.json` (y `%USERPROFILE%\.nothing_widgets_config.json` si aún queda de una versión anterior).