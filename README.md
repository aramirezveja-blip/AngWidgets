# Technical Documentation: ang Widgets for Windows 11

Complete technical reference for `ang_widgets.py` and its packaging workflow via `crear_app.bat`. This document covers the internal architecture, rendering primitives, Windows API integration, image and resource handling, persistence schema, memory budget, known limitations, privacy guarantees, uninstallation steps, and extension guide.

---

## 1. Overview and Technology Stack

**ang Widgets** is a local desktop application for Windows 11 written in a single Python module (`ang_widgets.py`) on top of Qt 6 (`PyQt6`). It uses a **frameless top-level widget** model featuring translucent glass panels, a minimalist dot-matrix aesthetic, and a central control panel residing in the system tray.

| Component | Technology / API | Technical Purpose |
| :--- | :--- | :--- |
| Runtime | Python 3.10+ (tested on 3.13) | Event loop, state management, and persistence |
| UI & 2D Rendering | `PyQt6` (`QtCore`, `QtGui`, `QtWidgets`) | Translucent windows, `QPainter`, image decoding, and system tray |
| System Metrics | `ctypes` (`kernel32.dll`) | Direct reads of RAM (`GlobalMemoryStatusEx`) and battery (`GetSystemPowerStatus`) |
| Auto-start | `winreg` (`HKCU\...\Run`) | Optional startup entry for the current Windows user |
| Configuration | `json`, `os`, `uuid` | Declarative scene serialization with atomic writes |
| Packaging | `PyInstaller` (`--onefile`, `--noconsole`) | Standalone PE executable without a console window |
| Geometry & Time | `math`, `datetime` | Polar trigonometry for the analog clock and local time formatting |

The application does **not** import any networking modules (`socket`, `urllib`, `requests`, or `QtNetwork`), does not require administrator privileges (UAC), and runs entirely offline.

---

## 2. System Architecture

The codebase is organized into four logical layers inside the same source file:

```text
+-------------------------------------------------------------------+
|                   Control Layer (AngWidgetsHub)                   |
|  - Branded header with logo & list    - Scrollable live inspector |
|  - QSystemTrayIcon & lifecycle        - Debounced save (350 ms)   |
+---------------------------+---------------------------------------+
                            | manages instances and state
                            v
+-------------------------------------------------------------------+
|                   Widget Layer (AngWidgetBase)                    |
|  WA_TranslucentBackground | FramelessWindowHint | CornerGrip      |
|  +--------------+----------------+-------------+---------+------+ |
|  | DotClock     | AnalogClock    | PhotoWidget | System  | Note | |
|  +------+-------+-------+--------+------+------+----+----+---+--+ |
+---------|---------------|---------------|------|----|--------|----+
          |               |               |      |             |
          v               v               v      v             v
+---------------------------------+ +------------+ +----------------+
| Rendering & Image Layer         | | Win32 Layer| | Persistence    |
| DOT_FONT (5x7) + draw_dot_text  | | ctypes /   | | Atomic JSON    |
| QImageReader + QPainter         | | winreg     | | (~/.ang_       |
| fit_size_for_photo              | |            | | widgets_...)   |
+---------------------------------+ +------------+ +----------------+
```

**Core design principles:**

* **Single GUI thread:** no worker threads or subprocesses are spawned. Periodic updates rely on `QTimer`, and `kernel32.dll` queries are synchronous microsecond calls.
* **Instance-coupled state:** each widget owns its properties and exposes `to_dict()` for serialization, avoiding duplicate state models.
* **Procedural rendering:** dot-matrix typography, glass shells, dot grids, and analog clock geometry are drawn directly in `paintEvent` using `QPainter`, removing external font or SVG dependencies.

---

## 3. Module Specification and Internal API

### 3.1 Global Constants and Resource Resolution

| Constant | Value | Purpose |
| :--- | :--- | :--- |
| `APP_NAME` | `"angWidgets"` | Registry value name for auto-start |
| `LEGACY_APP_NAME` | `"NothingWidgets"` | Previous registry name cleaned up automatically when toggling auto-start |
| `CONFIG_PATH` | `os.path.join(expanduser("~"), ".ang_widgets_config.json")` | Primary configuration file path |
| `LEGACY_CONFIG_PATH` | `os.path.join(expanduser("~"), ".nothing_widgets_config.json")` | Legacy path used for automatic migration |
| `ACCENT_RED` | `QColor("#D71921")` | Accent color for glyphs, clock hands, alerts, and resize grip |
| `MAX_IMAGE_DIM` | `1600` | Maximum length (px) of the longest edge when decoding photos |
| `MIN_WIDGET_W` / `MIN_WIDGET_H` | `130` / `100` | Minimum allowed widget dimensions |
| `PHOTO_PRESETS` | `(260x260, 420x420, 600x420, 780x440)` | Quick frame size buttons in the photo inspector |
| `FILL_MODE_KEYS` | `["cover", "contain", "stretch"]` | Internal keys mapped by index to the fill mode combo box |

**`resource_path(filename)`** resolves paths via `sys._MEIPASS` (the temporary directory where PyInstaller extracts `--add-data` assets) when frozen, or falls back to the directory containing `ang_widgets.py` when run as a script. This allows `logo.ico` and `logo.png` to work seamlessly in both modes.

### 3.2 Dot-Matrix Typography Engine (`DOT_FONT` and `draw_dot_text`)

`DOT_FONT` is a dictionary of 40 bitmap glyphs, each 7 rows tall (`0-9`, `A-Z`, `:`, `.`, `%`, and space). Alphanumeric characters and `%` use a `5x7` matrix; `:` and `.` use `2x7`; space uses `3x7`. Any unsupported character falls back to `" "`.

Given a string and a target `QRectF`, `draw_dot_text` computes:

$$
C_{\text{total}} = \sum_{i=1}^{n} w_i + \max(0, n - 1)
$$

$$
\text{cell} = \min\left(\frac{W_{\text{rect}}}{\max(1, C_{\text{total}})}, \frac{H_{\text{rect}}}{7}\right), \qquad d_{\text{dot}} = 0.72 \cdot \text{cell}
$$

where $w_i$ is the column width of each glyph and 1 column of fixed kerning separates adjacent glyphs. Each `#` pixel is rendered as a circle of diameter $d_{\text{dot}}$ centered in its cell. When `show_colon=False`, `:` glyphs are skipped while preserving their horizontal width to prevent layout jitter during blinking.

### 3.3 Optimized Image Loading and Aspect Sizing

**`load_scaled_image(path, max_dim=1600) -> QImage`**
1. Checks if the file exists; returns a null `QImage` otherwise.
2. Uses `QImageReader(path)` with `setAutoTransform(True)` to apply EXIF orientation automatically (common on phone photos).
3. Reads image header dimensions via `reader.size()`. If the longest edge exceeds `max_dim`, sets `reader.setScaledSize(...)` prior to `reader.read()` so decoders like libjpeg downscale during decoding rather than afterward.
4. Performs a fallback check using `QImage.scaled(..., KeepAspectRatio, SmoothTransformation)` in case the format or EXIF rotation still exceeds `max_dim`.

**`fit_size_for_photo(img_w, img_h, target_long=480, max_w=1200, max_h=900) -> (int, int)`**
Computes `(w, h)` preserving the ratio `img_w / img_h` with the longest edge equal to `target_long`, clamped independently between `[MIN_WIDGET_W/H, max_w/h]`. Invalid dimensions ($\le 0$) fall back to `(420, 420)`.

### 3.4 Native Windows 11 Integration (`ctypes` and `winreg`)

* **`MEMORYSTATUSEX` / `GlobalMemoryStatusEx`:** C structure matching the Win32 layout (`dwLength`, `dwMemoryLoad` as `c_ulong`, and seven `c_ulonglong` fields). `mem.dwLength = ctypes.sizeof(MEMORYSTATUSEX)` must be set prior to invocation. Consumes `dwMemoryLoad` (`0..100`).
* **`SYSTEM_POWER_STATUS` / `GetSystemPowerStatus`:** uses `ctypes.c_ubyte` for Windows' unsigned `BYTE` fields (`ACLineStatus`, `BatteryFlag`, `BatteryLifePercent`, `SystemStatusFlag`). Desktop PCs without a battery return `255`; the guard `0 <= pwr.BatteryLifePercent <= 100` maps unknown/absent batteries to `bat_pct = None`.
* **Registry (`winreg`):** manages the `angWidgets` (`REG_SZ`) value under `HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Run`. When frozen (`sys.frozen`), writes `"{sys.executable}" --minimized`; as a script, looks for `pythonw.exe` next to `sys.executable` (falling back to `sys.executable` if missing) and passes `"{script}" --minimized`. Toggling auto-start also deletes any legacy `NothingWidgets` entry.

### 3.5 Base Class `AngWidgetBase` and `CornerGrip`

`AngWidgetBase(QWidget)` encapsulates shared floating-window behavior:

* **Per-pixel transparency:** `WA_TranslucentBackground` requests alpha compositing from Windows 11's Desktop Window Manager (DWM).
* **Window flags (`apply_window_flags`):**
  * Base: `FramelessWindowHint | Tool` (removes system chrome, hides from taskbar, excludes from `Alt + Tab`).
  * `"desktop"`: adds `WindowStaysOnBottomHint`.
  * `"normal"`: standard Z-order.
  * `"top"`: adds `WindowStaysOnTopHint`.
  * Because `setWindowFlags()` hides windows internally in Qt, `self.show()` is re-invoked when `show_after` and `visible_state` are true.
* **Shell painting (`paint_widget_shell`):**
  * Builds a rounded `QPainterPath` on `QRectF(1, 1, w - 2, h - 2)` with effective radius `min(radius, (w - 2) / 2, (h - 2) / 2)`.
  * Glass fill: `alpha_255 = int(bg_alpha * 2.55)` over `rgb(14, 15, 18)` (dark) or `rgb(244, 244, 246)` (light). At `bg_alpha == 0`, no background is drawn.
  * Dot grid: `0.9 px` radius dots spaced every `14 px` with alpha `18/255`, clipped to the path, drawn only when `show_dot_grid=True` and `alpha_255 > 5`.
  * Thin border: `1.1 px` stroke with alpha `55/255` when `draw_border` and `show_border` are enabled.
* **Dragging & resizing:** dragging tracks `_drag_pos` in global coordinates during `mousePressEvent`/`mouseMoveEvent`. Resizing uses `CornerGrip(QSizeGrip)` (`20x20 px` at the bottom-right corner), showing three subtle dots that turn `ACCENT_RED` on hover. When `locked=True`, the grip is hidden and dragging is disabled.

### 3.6 Widget Catalog (`WIDGET_MAP`)

| Key | Class | Default Size | Timer | Technical Behavior |
| :--- | :--- | :--- | :--- | :--- |
| `dot_clock` | `DotClockWidget` | `300x145` | `1000 ms` | Dot-matrix time and date. Toggles `_tick` to blink `:` in `ACCENT_RED`. Supports 12h/24h formats. |
| `analog_clock` | `AnalogClockWidget` | `210x210`, `r=105` | `1000 ms` | Dial radius `0.42 * min(w, h)`, 12 dot markers at `0.88r` (12 o'clock in red), polar hands shifted by `-90 deg`. |
| `photo` | `PhotoWidget` | `420x420` (auto-fitted on creation) | None | Decodes up to `1600 px`, supports `cover`, `contain`, `stretch`, centered zoom (`100%..300%`), and grayscale conversion preserving PNG alpha via `CompositionMode_DestinationIn`. |
| `system` | `SystemStatsWidget` | `280x140` | `2500 ms` | Two 16-dot bars for RAM and battery. Highlights `ACCENT_RED` when RAM >= 80% or battery <= 20%. Displays `PC AC ON` on desktops. |
| `note` | `NoteWidget` | `270x210` | None | Fixed `NOTAS` header for dragging and a transparent `QTextEdit` connected to `schedule_save()`. |

**Framing and zoom in `PhotoWidget`:**
Zoom (`100..300`) is applied directly in `paintEvent` by mapping source and destination `QRectF` regions in `painter.drawPixmap(...)` without creating scaled pixmap copies in RAM:
* `cover`: computes `scale = max(ww / pw, wh / ph) * (zoom / 100)`, crops the centered source window, and fills the entire frame.
* `contain`: computes `scale = min(ww / pw, wh / ph) * (zoom / 100)` and centers the full image inside the frame.
* `stretch`: scales directly to `(ww * zoom / 100, wh * zoom / 100)` centered.

### 3.7 Central Controller (`AngWidgetsHub`)

* **Re-entrancy guard (`_updating_ui`):** prevents recursive signal loops between manual desktop resizing (`resizeEvent -> sync_size_if_selected`) and inspector controls (`QSlider`/`QSpinBox -> _on_size_changed -> widget.resize`).
* **Aspect ratio lock (`chk_keep_ratio`):** recalculates the opposite axis using `_aspect_ratio = w / max(1, h)` and re-clamps both axes if either hits `[MIN_WIDGET_W/H, max_w/h]`.
* **Dynamic screen bounds:** queries `QApplication.primaryScreen().availableGeometry()` at startup to set slider ceilings (`max(1200, avail.width())` and `max(900, avail.height())`).
* **Debounced saving:** `self._save_timer` (single-shot `350 ms`) coalesces rapid drags, slider changes, or typing into a single disk write.
* **Tray lifecycle:** `app.setQuitOnLastWindowClosed(False)` plus `closeEvent` (`event.ignore(); self.hide()`) keeps widgets alive when closing the panel. `quit_app()` performs a final synchronous save, closes all widgets, hides the tray icon, and exits cleanly.

---

## 4. Persistence Schema (`.ang_widgets_config.json`)

Configuration is stored at `%USERPROFILE%\.ang_widgets_config.json` in UTF-8 (2-space indent) using atomic writes (`.tmp` + `os.replace`).

### Common Fields

| Field | Type | Range / Values | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `string` | UUID v4 | Generated | Unique widget instance identifier |
| `type` | `string` | Key in `WIDGET_MAP` | Required | Widget class to instantiate |
| `title` | `string` | Text | `display_name` | Label shown in the panel list |
| `visible` | `bool` | `true` / `false` | `true` | Visibility on the desktop |
| `locked` | `bool` | `true` / `false` | `false` | Locks position and size |
| `layer` | `string` | `desktop`, `normal`, `top` | `"desktop"` | Window Z-order layer |
| `theme` | `string` | `dark`, `light` | `"dark"` | Glass and foreground theme |
| `bg_alpha` | `int` | `0` – `95` | `45` | Background opacity percentage |
| `show_border` | `bool` | `true` / `false` | `true` | Thin rounded border |
| `show_dot_grid` | `bool` | `true` / `false` | `true` | Interior dot grid pattern |
| `radius` | `int` | `0` – `220` | `26` (`105` for analog clock) | Corner radius in pixels |
| `x`, `y` | `int` | Screen coordinates | `100` | Top-left window position |
| `w`, `h` | `int` | `>= 130` / `>= 100` | Varies by type | Width and height in pixels |

### Type-Specific Fields

| Type | Field | Type | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `dot_clock` | `use_12h` | `bool` | `false` | Enables 12-hour clock format |
| `dot_clock` | `blink_colon` | `bool` | `true` | Blinks `:` (editable via JSON) |
| `photo` | `image_path` | `string` | `""` | Absolute path to the local image file |
| `photo` | `grayscale` | `bool` | `false` | Enables black-and-white filter |
| `photo` | `fill_mode` | `string` | `"cover"` | `cover`, `contain`, or `stretch` |
| `photo` | `zoom` | `int` | `100` (`100..300`) | Centered zoom percentage |
| `note` | `text` | `string` | `""` | Plain text content |

### Migration and Recovery

If `.ang_widgets_config.json` does not exist but `.nothing_widgets_config.json` does, `load_all()` imports the legacy scene and writes it to `.ang_widgets_config.json`. If neither file exists or parsing fails, it initializes a default layout with `dot_clock`, `system`, and `analog_clock`.

---

## 5. Performance and Memory Budget

### 5.1 Image Buffer Footprint

Uncompressed image memory equals `W * H * bytes_per_pixel` (`4 B` for `ARGB32`, `1 B` for `Grayscale8`):

| Scenario | Resolution | Format | Approximate RAM |
| :--- | :--- | :--- | :--- |
| 12 MP phone photo (unscaled) | `4000 x 3000` | `ARGB32` (4 B) | `48.0 MB` (`45.78 MiB`) |
| 4K UHD photo (unscaled) | `3840 x 2160` | `ARGB32` (4 B) | `33.2 MB` (`31.64 MiB`) |
| Capped 4:3 photo (`MAX_IMAGE_DIM=1600`) | `1600 x 1200` | `ARGB32` (4 B) | `7.68 MB` (`7.32 MiB`) |
| Capped 1:1 photo (`MAX_IMAGE_DIM=1600`) | `1600 x 1600` | `ARGB32` (4 B) | `10.24 MB` (`9.77 MiB`) |
| Grayscale copy, no alpha (JPG) | `1600 x 1200` | `Grayscale8` (1 B) | `1.92 MB` (`1.83 MiB`) |
| Grayscale copy, with alpha (PNG) | `1600 x 1200` | `ARGB32` (4 B) | `7.68 MB` (`7.32 MiB`) |

When `grayscale=False`, `_render_pixmap` shares backing data with `_raw_pixmap` (Qt copy-on-write). When `grayscale=True`, both remain in memory so the filter can be toggled off instantly without re-reading disk.

Each translucent window also holds a backing store proportional to `w * h * DPR^2 * 4` bytes. At `125%` scaling (`DPR = 1.25`), a `600 x 420` widget uses roughly `1.57 MB` for its window surface.

### 5.2 Typical Idle Footprint and Measurement

With the control panel hidden in the tray and 3–5 standard widgets (clocks, system monitor, notes), typical Windows 11 memory usage is **45–65 MB RAM**, staying under 100 MB with 1–4 photos. Loading 7–8 large photos simultaneously (especially grayscale PNGs with alpha) can approach or exceed 100 MB. Idle CPU usage is negligible (`1 Hz` per clock, `0.4 Hz` for system stats).

To inspect live usage in PowerShell:

```powershell
Get-Process -Name "angWidgets" -ErrorAction SilentlyContinue |
  Select-Object Name, Id,
    @{N="WorkingSet_MB";E={[math]::Round($_.WorkingSet64 / 1MB, 2)}},
    @{N="Private_MB";E={[math]::Round($_.PrivateMemorySize64 / 1MB, 2)}},
    @{N="CPU_s";E={[math]::Round($_.CPU, 2)}}
```

*(If running directly from source without compiling, replace `"angWidgets"` with `"pythonw"`).*

---

## 6. Packaging, Icons, and Deployment (`crear_app.bat`)

### Preparing the Logo

Place `logo.png` in the project directory and generate `logo.ico` (required for Windows PE executable icons) via `cmd`:

```bat
python -m pip install pillow
python -c "from PIL import Image; img = Image.open('logo.png').convert('RGBA'); img.save('logo.ico', sizes=[(16,16),(32,32),(48,48),(64,64),(128,128),(256,256)])"
```

### Build Stages in `crear_app.bat`

1. **Interpreter detection:** checks `python` before `py` for compatibility with both Microsoft Store and `python.org` installations.
2. **Dependencies:** upgrades `PyQt6` and `pyinstaller` via `-m pip` (independent of whether `Scripts` is in `PATH`).
3. **Compilation:** runs PyInstaller with `--noconsole --onefile --clean --name "angWidgets"`, embedding `logo.ico` and `logo.png` when present.
4. **Shortcut creation:** creates `%USERPROFILE%\Desktop\ang Widgets.lnk` pointing to `dist\angWidgets.exe` and binds its icon to embedded resource `0`.

**Operational notes:**
* `--onefile` executables unpack to `%TEMP%\_MEIxxxxxx` on launch, taking 5–15 seconds on cold start. Remove `--onefile` to build in `--onedir` mode for ~1 second startup.
* Always close the running instance from the system tray before rebuilding so Windows can overwrite `dist\angWidgets.exe`.
* Running `pythonw ang_widgets.py` directly avoids the false positives commonly triggered by unsigned PyInstaller binaries in Windows Defender or SmartScreen.

---

## 7. Extension Guide (Adding a New Widget)

1. Subclass `AngWidgetBase` with a unique `widget_type` key and a default `display_name`.
2. Draw the shell via `self.paint_widget_shell(painter)` inside `paintEvent`, or compose child widgets using a `QLayout`.
3. Optionally override `to_dict()`, `build_extra_menu(menu)`, and `refresh_style()` for custom properties, menu actions, or QSS styling.
4. Register the class in `WIDGET_MAP` and add a creation button in `AngWidgetsHub`.

---

## 8. Troubleshooting, Known Limitations, Privacy, and Uninstallation

### Common Issues

| Symptom | Likely Cause | Fix |
| :--- | :--- | :--- |
| `dist\angWidgets.exe` is missing after running `.bat` | Build step failed or antivirus quarantined the binary | Run `crear_app.bat` from `cmd` to inspect the error; check Windows Security Protection History |
| Visual artifacts on translucent windows | Graphics backend incompatibility with `WA_TranslucentBackground` | Add `os.environ["QT_OPENGL"] = "software"` before `QApplication(sys.argv)` |
| Cannot drag a widget when `bg_alpha=0` | Fully transparent pixels (`alpha=0`) pass mouse clicks through to the desktop on Windows | Drag directly over visible strokes (digits, hands, border) or temporarily raise `bg_alpha` |
| Clicking inside a note does not move it | `QTextEdit` captures mouse events inside the text area | Drag from the `NOTAS` header or outer margins |
| Desktop shortcut still shows the old icon | Windows Explorer icon cache | Delete the old `.lnk` file on the Desktop before re-running `crear_app.bat` |

### Known Limitations

1. **`Win + D` (Show Desktop):** using `WindowStaysOnBottomHint` avoids hooking into internal Windows shell windows (`Progman`/`WorkerW`) for better Windows 11 stability, but `Win + D` may temporarily minimize/hide the widgets.
2. **No single-instance lock:** there is no `QLocalServer` or Win32 mutex check yet; launching the executable twice starts two concurrent processes competing for the same config file.
3. **Monitor disconnection:** saved `x` and `y` coordinates are not yet clamped back into the active virtual desktop when disconnecting a secondary monitor.
4. **Dual memory retention in grayscale mode:** `PhotoWidget` keeps both `_raw_pixmap` and `_render_pixmap` in memory when `grayscale=True` so toggling the filter back off is instantaneous.
5. **Unexposed `blink_colon` toggle:** `blink_colon` is persisted and honored by `DotClockWidget`, but does not currently have a checkbox in the control panel UI.

### Privacy

* **Zero network traffic or telemetry:** the application contains no networking code and sends no data anywhere.
* **No admin elevation required:** runs entirely under standard user permissions.
* **Local footprint only:** the only files written by the app are `%USERPROFILE%\.ang_widgets_config.json` (plus a transient `.tmp` file during atomic saves) and, only if you enable the auto-start checkbox, the `angWidgets` value under `HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Run`.

### Uninstallation

1. Uncheck **Iniciar automaticamente con Windows 11** in the control panel (or disable it via **Task Manager → Startup apps**).
2. Right-click the **ang Widgets** icon in the system tray and choose **Cerrar aplicacion**.
3. Delete the project folder (including `build\`, `dist\`, and `angWidgets.spec` if present).
4. Delete the `ang Widgets.lnk` shortcut from your Desktop.
5. Delete `%USERPROFILE%\.ang_widgets_config.json` (and `%USERPROFILE%\.nothing_widgets_config.json` if still present from an earlier version).
