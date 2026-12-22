import ctypes
import json
import math
import os
import sys
import uuid
import winreg
from datetime import datetime

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer
from PyQt6.QtGui import (
    QAction,
    QBrush,
    QColor,
    QIcon,
    QImage,
    QImageReader,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QPushButton,
    QScrollArea,
    QSizeGrip,
    QSlider,
    QSpinBox,
    QStyle,
    QSystemTrayIcon,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

APP_NAME = "angWidgets"
LEGACY_APP_NAME = "NothingWidgets"
CONFIG_PATH = os.path.join(os.path.expanduser("~"), ".ang_widgets_config.json")
LEGACY_CONFIG_PATH = os.path.join(os.path.expanduser("~"), ".nothing_widgets_config.json")
ACCENT_RED = QColor("#D71921")
MAX_IMAGE_DIM = 1600
MIN_WIDGET_W = 130
MIN_WIDGET_H = 100

DIAS_ES = ["LUN", "MAR", "MIE", "JUE", "VIE", "SAB", "DOM"]
MESES_ES = [
    "", "ENE", "FEB", "MAR", "ABR", "MAY", "JUN",
    "JUL", "AGO", "SEP", "OCT", "NOV", "DIC",
]

# Fuente Dot-Matrix 5x7 integrada (no requiere instalar tipografias externas)
DOT_FONT = {
    "0": [".###.", "#...#", "#..##", "#.#.#", "##..#", "#...#", ".###."],
    "1": ["..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."],
    "2": [".###.", "#...#", "....#", "..##.", ".#...", "#....", "#####"],
    "3": [".###.", "#...#", "....#", "..##.", "....#", "#...#", ".###."],
    "4": ["...#.", "..##.", ".#.#.", "#..#.", "#####", "...#.", "...#."],
    "5": ["#####", "#....", "####.", "....#", "....#", "#...#", ".###."],
    "6": [".###.", "#....", "####.", "#...#", "#...#", "#...#", ".###."],
    "7": ["#####", "....#", "...#.", "..#..", ".#...", ".#...", ".#..."],
    "8": [".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###."],
    "9": [".###.", "#...#", "#...#", ".####", "....#", "...#.", ".##.."],
    ":": ["..", "..", ".#", "..", ".#", "..", ".."],
    ".": ["..", "..", "..", "..", "..", "..", ".#"],
    "%": ["##..#", "##.#.", "..#..", ".#...", "#..##", "...##", "....."],
    " ": ["...", "...", "...", "...", "...", "...", "..."],
    "A": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "B": ["####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."],
    "C": [".###.", "#...#", "#....", "#....", "#....", "#...#", ".###."],
    "D": ["####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."],
    "E": ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
    "F": ["#####", "#....", "#....", "####.", "#....", "#....", "#...."],
    "G": [".###.", "#...#", "#....", "#..##", "#...#", "#...#", ".###."],
    "H": ["#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "I": [".###.", "..#..", "..#..", "..#..", "..#..", "..#..", ".###."],
    "J": ["..###", "...#.", "...#.", "...#.", "#..#.", "#..#.", ".##.."],
    "K": ["#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"],
    "L": ["#....", "#....", "#....", "#....", "#....", "#....", "#####"],
    "M": ["#...#", "##.##", "#.#.#", "#...#", "#...#", "#...#", "#...#"],
    "N": ["#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"],
    "O": [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "P": ["####.", "#...#", "#...#", "####.", "#....", "#....", "#...."],
    "Q": [".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"],
    "R": ["####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"],
    "S": [".####", "#....", "#....", ".###.", "....#", "....#", "####."],
    "T": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."],
    "U": ["#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "V": ["#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."],
    "W": ["#...#", "#...#", "#...#", "#...#", "#.#.#", "##.##", "#...#"],
    "X": ["#...#", "#...#", ".#.#.", "..#..", ".#.#.", "#...#", "#...#"],
    "Y": ["#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."],
    "Z": ["#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"],
}

PHOTO_PRESETS = [
    ("260x260", 260, 260),
    ("420x420", 420, 420),
    ("600x420", 600, 420),
    ("780x440", 780, 440),
]

FILL_MODE_KEYS = ["cover", "contain", "stretch"]


def resource_path(filename):
    """Resuelve rutas tanto en modo script como dentro de un ejecutable PyInstaller."""
    base_dir = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base_dir, filename)


def draw_dot_text(painter, text, rect, color, accent_color=None, show_colon=True):
    """Dibuja texto en matriz de puntos reales centrado dentro de rect."""
    text = text.upper()
    glyphs = [DOT_FONT.get(ch, DOT_FONT[" "]) for ch in text]
    if not glyphs:
        return

    cols_list = [len(g[0]) for g in glyphs]
    total_cols = sum(cols_list) + max(0, len(glyphs) - 1)
    rows = 7

    cell = min(rect.width() / max(1, total_cols), rect.height() / rows)
    dot_d = cell * 0.72
    total_w = total_cols * cell
    total_h = rows * cell
    start_x = rect.x() + (rect.width() - total_w) / 2.0
    start_y = rect.y() + (rect.height() - total_h) / 2.0

    painter.setPen(Qt.PenStyle.NoPen)
    col_offset = 0
    for ch, glyph in zip(text, glyphs):
        is_colon = ch == ":"
        if is_colon and not show_colon:
            col_offset += len(glyph[0]) + 1
            continue
        brush_color = accent_color if (is_colon and accent_color) else color
        painter.setBrush(QBrush(brush_color))
        for r, row_str in enumerate(glyph):
            for c, pixel in enumerate(row_str):
                if pixel == "#":
                    cx = start_x + (col_offset + c) * cell + (cell - dot_d) / 2.0
                    cy = start_y + r * cell + (cell - dot_d) / 2.0
                    painter.drawEllipse(QRectF(cx, cy, dot_d, dot_d))
        col_offset += len(glyph[0]) + 1


def load_scaled_image(path, max_dim=MAX_IMAGE_DIM):
    """Carga una imagen aplicando rotacion EXIF y limitando su lado mayor."""
    if not path or not os.path.exists(path):
        return QImage()
    reader = QImageReader(path)
    reader.setAutoTransform(True)
    size = reader.size()
    if size.isValid() and max(size.width(), size.height()) > max_dim:
        scaled = size.scaled(max_dim, max_dim, Qt.AspectRatioMode.KeepAspectRatio)
        reader.setScaledSize(scaled)
    img = reader.read()
    if img.isNull():
        return QImage()
    if max(img.width(), img.height()) > max_dim:
        img = img.scaled(
            max_dim,
            max_dim,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
    return img


def fit_size_for_photo(img_w, img_h, target_long=480, max_w=1200, max_h=900):
    """Calcula un ancho y alto acordes a la proporcion real de la imagen."""
    if img_w <= 0 or img_h <= 0:
        return 420, 420
    ratio = img_w / img_h
    if ratio >= 1.0:
        w = target_long
        h = round(w / ratio)
    else:
        h = target_long
        w = round(h * ratio)
    w = max(MIN_WIDGET_W, min(w, max_w))
    h = max(MIN_WIDGET_H, min(h, max_h))
    return w, h


# --- Utilidades nativas de Windows 11 (RAM, Bateria, Autoarranque) ---

class MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [
        ("dwLength", ctypes.c_ulong),
        ("dwMemoryLoad", ctypes.c_ulong),
        ("ullTotalPhys", ctypes.c_ulonglong),
        ("ullAvailPhys", ctypes.c_ulonglong),
        ("ullTotalPageFile", ctypes.c_ulonglong),
        ("ullAvailPageFile", ctypes.c_ulonglong),
        ("ullTotalVirtual", ctypes.c_ulonglong),
        ("ullAvailVirtual", ctypes.c_ulonglong),
        ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
    ]


class SYSTEM_POWER_STATUS(ctypes.Structure):
    _fields_ = [
        ("ACLineStatus", ctypes.c_ubyte),
        ("BatteryFlag", ctypes.c_ubyte),
        ("BatteryLifePercent", ctypes.c_ubyte),
        ("SystemStatusFlag", ctypes.c_ubyte),
        ("BatteryLifeTime", ctypes.c_ulong),
        ("BatteryFullLifeTime", ctypes.c_ulong),
    ]


def get_windows_stats():
    mem = MEMORYSTATUSEX()
    mem.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
    ram_pct = 0
    if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(mem)):
        ram_pct = int(mem.dwMemoryLoad)

    pwr = SYSTEM_POWER_STATUS()
    bat_pct = None
    charging = False
    if ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(pwr)):
        if 0 <= pwr.BatteryLifePercent <= 100:
            bat_pct = int(pwr.BatteryLifePercent)
            charging = pwr.ACLineStatus == 1
    return ram_pct, bat_pct, charging


def is_autostart_enabled():
    try:
        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Run",
            0,
            winreg.KEY_READ,
        )
        winreg.QueryValueEx(key, APP_NAME)
        winreg.CloseKey(key)
        return True
    except OSError:
        return False


def set_autostart(enabled):
    try:
        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Run",
            0,
            winreg.KEY_SET_VALUE,
        )
        # Limpia cualquier entrada previa de versiones anteriores
        try:
            winreg.DeleteValue(key, LEGACY_APP_NAME)
        except FileNotFoundError:
            pass

        if enabled:
            if getattr(sys, "frozen", False):
                cmd = f'"{sys.executable}" --minimized'
            else:
                candidate = sys.executable.replace("python.exe", "pythonw.exe")
                pyw = candidate if os.path.exists(candidate) else sys.executable
                script = os.path.abspath(__file__)
                cmd = f'"{pyw}" "{script}" --minimized'
            winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, cmd)
        else:
            try:
                winreg.DeleteValue(key, APP_NAME)
            except FileNotFoundError:
                pass
        winreg.CloseKey(key)
    except OSError:
        pass


MENU_STYLE = """
QMenu {
    background-color: #111214;
    color: #f4f4f5;
    border: 1px solid #2e3036;
    border-radius: 10px;
    padding: 5px;
    font-family: 'Segoe UI';
}
QMenu::item {
    padding: 6px 16px;
    border-radius: 6px;
}
QMenu::item:selected {
    background-color: #D71921;
    color: #ffffff;
}
"""


class CornerGrip(QSizeGrip):
    """Tirador de esquina discreto para redimensionar arrastrando."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setFixedSize(20, 20)
        self.setCursor(Qt.CursorShape.SizeFDiagCursor)
        self._hovered = False

    def enterEvent(self, event):
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        parent = self.parent()
        is_dark = (parent.theme == "dark") if parent and hasattr(parent, "theme") else True
        if self._hovered:
            color = ACCENT_RED
        else:
            color = QColor(255, 255, 255, 115) if is_dark else QColor(17, 17, 17, 115)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(color))
        w, h = self.width(), self.height()
        p.drawEllipse(QPointF(w - 6, h - 6), 2.1, 2.1)
        p.drawEllipse(QPointF(w - 11.5, h - 6), 1.4, 1.4)
        p.drawEllipse(QPointF(w - 6, h - 11.5), 1.4, 1.4)


class AngWidgetBase(QWidget):
    widget_type = "base"
    display_name = "Widget"

    def __init__(self, manager, data=None):
        super().__init__()
        self.manager = manager
        data = data or {}
        self.widget_id = data.get("id", str(uuid.uuid4()))
        self.title = data.get("title", self.display_name)
        self.visible_state = data.get("visible", True)
        self.locked = data.get("locked", False)
        self.layer = data.get("layer", "desktop")  # desktop | normal | top
        self.theme = data.get("theme", "dark")  # dark | light
        self.bg_alpha = data.get("bg_alpha", 45)  # 0 - 95
        self.show_border = data.get("show_border", True)
        self.show_dot_grid = data.get("show_dot_grid", True)
        self.radius = data.get("radius", 26)
        self._drag_pos = None

        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self.open_context_menu)
        self.apply_window_flags(show_after=False)

        self.grip = CornerGrip(self)
        self.grip.setVisible(not self.locked)

        self.setMinimumSize(MIN_WIDGET_W, MIN_WIDGET_H)
        self.setGeometry(
            data.get("x", 100),
            data.get("y", 100),
            data.get("w", 280),
            data.get("h", 150),
        )

    def fg_color(self):
        return QColor("#FFFFFF") if self.theme == "dark" else QColor("#111111")

    def muted_color(self):
        return QColor(255, 255, 255, 145) if self.theme == "dark" else QColor(17, 17, 17, 145)

    def apply_window_flags(self, show_after=True):
        flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool
        if self.layer == "desktop":
            flags |= Qt.WindowType.WindowStaysOnBottomHint
        elif self.layer == "top":
            flags |= Qt.WindowType.WindowStaysOnTopHint
        self.setWindowFlags(flags)
        if show_after and self.visible_state:
            self.show()

    def paint_widget_shell(self, painter, draw_border=True):
        rect = QRectF(1, 1, self.width() - 2, self.height() - 2)
        path = QPainterPath()
        r = min(self.radius, rect.width() / 2.0, rect.height() / 2.0)
        path.addRoundedRect(rect, r, r)

        alpha_255 = int(self.bg_alpha * 2.55)
        if alpha_255 > 0:
            base = (
                QColor(14, 15, 18, alpha_255)
                if self.theme == "dark"
                else QColor(244, 244, 246, alpha_255)
            )
            painter.fillPath(path, QBrush(base))

        if self.show_dot_grid and alpha_255 > 5:
            painter.save()
            painter.setClipPath(path)
            dot_c = QColor(255, 255, 255, 18) if self.theme == "dark" else QColor(0, 0, 0, 18)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(dot_c))
            step = 14
            for x in range(10, self.width() - 6, step):
                for y in range(10, self.height() - 6, step):
                    painter.drawEllipse(QPointF(x, y), 0.9, 0.9)
            painter.restore()

        if draw_border and self.show_border:
            border_c = QColor(255, 255, 255, 55) if self.theme == "dark" else QColor(20, 20, 20, 55)
            painter.setPen(QPen(border_c, 1.1))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(path)
        return path

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.paint_widget_shell(painter)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.grip.move(self.width() - 20, self.height() - 20)
        self.grip.raise_()
        if self.manager is not None:
            self.manager.sync_size_if_selected(self)
            self.manager.schedule_save()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.manager.select_widget_in_hub(self)
            if not self.locked:
                self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
                event.accept()

    def mouseMoveEvent(self, event):
        if self._drag_pos is not None and not self.locked:
            self.move(event.globalPosition().toPoint() - self._drag_pos)
            event.accept()

    def mouseReleaseEvent(self, event):
        if self._drag_pos is not None:
            self._drag_pos = None
            self.manager.schedule_save()

    def build_extra_menu(self, menu):
        pass

    def open_context_menu(self, pos):
        menu = QMenu(self)
        menu.setStyleSheet(MENU_STYLE)

        self.build_extra_menu(menu)
        if not menu.isEmpty():
            menu.addSeparator()

        edit_act = QAction("Personalizar en panel...", self)
        edit_act.triggered.connect(lambda: self.manager.open_hub_for(self))
        menu.addAction(edit_act)

        lock_act = QAction("Desbloquear" if self.locked else "Bloquear posicion", self)
        lock_act.triggered.connect(self.toggle_lock)
        menu.addAction(lock_act)

        menu.addSeparator()
        del_act = QAction("Eliminar widget", self)
        del_act.triggered.connect(lambda: self.manager.remove_widget(self))
        menu.addAction(del_act)

        menu.exec(self.mapToGlobal(pos))

    def toggle_lock(self):
        self.locked = not self.locked
        self.grip.setVisible(not self.locked)
        self.manager.sync_inspector_if_selected(self)
        self.manager.schedule_save()

    def refresh_style(self):
        self.grip.update()
        self.update()

    def to_dict(self):
        return {
            "id": self.widget_id,
            "type": self.widget_type,
            "title": self.title,
            "visible": self.visible_state,
            "locked": self.locked,
            "layer": self.layer,
            "theme": self.theme,
            "bg_alpha": self.bg_alpha,
            "show_border": self.show_border,
            "show_dot_grid": self.show_dot_grid,
            "radius": self.radius,
            "x": self.x(),
            "y": self.y(),
            "w": self.width(),
            "h": self.height(),
        }


class DotClockWidget(AngWidgetBase):
    widget_type = "dot_clock"
    display_name = "Reloj Dot-Matrix"

    def __init__(self, manager, data=None):
        data = data or {}
        data.setdefault("w", 300)
        data.setdefault("h", 145)
        super().__init__(manager, data)
        self.use_12h = data.get("use_12h", False)
        self.blink_colon = data.get("blink_colon", True)
        self._tick = True

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._on_tick)
        self.timer.start(1000)

    def _on_tick(self):
        self._tick = not self._tick
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.paint_widget_shell(painter)

        now = datetime.now()
        time_str = now.strftime("%I:%M" if self.use_12h else "%H:%M")
        date_str = f"{DIAS_ES[now.weekday()]} {now.day:02d} {MESES_ES[now.month]}"

        pad_x = self.width() * 0.10
        time_rect = QRectF(
            pad_x, self.height() * 0.18, self.width() - 2 * pad_x, self.height() * 0.48
        )
        draw_dot_text(
            painter,
            time_str,
            time_rect,
            self.fg_color(),
            accent_color=ACCENT_RED,
            show_colon=(self._tick if self.blink_colon else True),
        )

        date_rect = QRectF(
            pad_x, self.height() * 0.72, self.width() - 2 * pad_x, self.height() * 0.16
        )
        draw_dot_text(painter, date_str, date_rect, self.muted_color())

    def to_dict(self):
        d = super().to_dict()
        d["use_12h"] = self.use_12h
        d["blink_colon"] = self.blink_colon
        return d


class AnalogClockWidget(AngWidgetBase):
    widget_type = "analog_clock"
    display_name = "Reloj Analogico"

    def __init__(self, manager, data=None):
        data = data or {}
        data.setdefault("w", 210)
        data.setdefault("h", 210)
        data.setdefault("radius", 105)
        super().__init__(manager, data)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update)
        self.timer.start(1000)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.paint_widget_shell(painter)

        cx, cy = self.width() / 2.0, self.height() / 2.0
        r = min(self.width(), self.height()) * 0.42
        fg = self.fg_color()
        muted = self.muted_color()

        painter.setPen(Qt.PenStyle.NoPen)
        for i in range(12):
            angle = math.radians(i * 30 - 90)
            px = cx + math.cos(angle) * (r * 0.88)
            py = cy + math.sin(angle) * (r * 0.88)
            dot_r = 3.2 if i % 3 == 0 else 1.8
            painter.setBrush(QBrush(ACCENT_RED if i == 0 else (fg if i % 3 == 0 else muted)))
            painter.drawEllipse(QPointF(px, py), dot_r, dot_r)

        now = datetime.now()
        sec_a = math.radians(now.second * 6 - 90)
        min_a = math.radians((now.minute + now.second / 60.0) * 6 - 90)
        hr_a = math.radians(((now.hour % 12) + now.minute / 60.0) * 30 - 90)

        painter.setPen(QPen(fg, 4.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(
            QPointF(cx, cy),
            QPointF(cx + math.cos(hr_a) * r * 0.48, cy + math.sin(hr_a) * r * 0.48),
        )

        painter.setPen(QPen(fg, 3.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(
            QPointF(cx, cy),
            QPointF(cx + math.cos(min_a) * r * 0.72, cy + math.sin(min_a) * r * 0.72),
        )

        painter.setPen(QPen(ACCENT_RED, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(
            QPointF(cx, cy),
            QPointF(cx + math.cos(sec_a) * r * 0.78, cy + math.sin(sec_a) * r * 0.78),
        )

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(ACCENT_RED))
        painter.drawEllipse(QPointF(cx, cy), 4.2, 4.2)


class PhotoWidget(AngWidgetBase):
    widget_type = "photo"
    display_name = "Marco de Foto"

    def __init__(self, manager, data=None):
        data = data or {}
        data.setdefault("w", 420)
        data.setdefault("h", 420)
        super().__init__(manager, data)
        self.image_path = data.get("image_path", "")
        self.grayscale = data.get("grayscale", False)
        mode = data.get("fill_mode", "cover")
        self.fill_mode = mode if mode in FILL_MODE_KEYS else "cover"
        self.zoom = max(100, min(300, int(data.get("zoom", 100))))
        self._raw_pixmap = QPixmap()
        self._render_pixmap = QPixmap()
        self.load_image(self.image_path)

    def load_image(self, path):
        self.image_path = path
        self._raw_pixmap = QPixmap()
        self._render_pixmap = QPixmap()
        img = load_scaled_image(path, MAX_IMAGE_DIM)
        if not img.isNull():
            self._raw_pixmap = QPixmap.fromImage(img)
        self._rebuild_pixmap()

    def _rebuild_pixmap(self):
        if self._raw_pixmap.isNull():
            self._render_pixmap = QPixmap()
        elif self.grayscale:
            src = self._raw_pixmap.toImage()
            if src.hasAlphaChannel():
                gray = (
                    src.convertToFormat(QImage.Format.Format_Grayscale8)
                    .convertToFormat(QImage.Format.Format_ARGB32)
                )
                p = QPainter(gray)
                p.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
                p.drawImage(0, 0, src)
                p.end()
            else:
                gray = src.convertToFormat(QImage.Format.Format_Grayscale8)
            self._render_pixmap = QPixmap.fromImage(gray)
        else:
            self._render_pixmap = self._raw_pixmap
        self.update()

    def set_grayscale(self, enabled):
        if self.grayscale != enabled:
            self.grayscale = enabled
            self._rebuild_pixmap()

    def has_image(self):
        return not self._render_pixmap.isNull()

    def image_size(self):
        return self._render_pixmap.width(), self._render_pixmap.height()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

        rect = QRectF(1, 1, self.width() - 2, self.height() - 2)
        path = QPainterPath()
        r = min(self.radius, rect.width() / 2.0, rect.height() / 2.0)
        path.addRoundedRect(rect, r, r)

        if self.has_image():
            if self.bg_alpha > 0:
                self.paint_widget_shell(painter, draw_border=False)

            painter.save()
            painter.setClipPath(path)

            pw = self._render_pixmap.width()
            ph = self._render_pixmap.height()
            ww = self.width()
            wh = self.height()
            zoom_f = self.zoom / 100.0

            if pw > 0 and ph > 0 and ww > 0 and wh > 0:
                if self.fill_mode == "cover":
                    scale = max(ww / pw, wh / ph) * zoom_f
                    sw = min(float(pw), ww / scale)
                    sh = min(float(ph), wh / scale)
                    sx = max(0.0, (pw - sw) / 2.0)
                    sy = max(0.0, (ph - sh) / 2.0)
                    painter.drawPixmap(
                        QRectF(0, 0, ww, wh),
                        self._render_pixmap,
                        QRectF(sx, sy, sw, sh),
                    )
                elif self.fill_mode == "contain":
                    scale = min(ww / pw, wh / ph) * zoom_f
                    dw = pw * scale
                    dh = ph * scale
                    dx = (ww - dw) / 2.0
                    dy = (wh - dh) / 2.0
                    painter.drawPixmap(
                        QRectF(dx, dy, dw, dh),
                        self._render_pixmap,
                        QRectF(0, 0, pw, ph),
                    )
                else:
                    dw = ww * zoom_f
                    dh = wh * zoom_f
                    dx = (ww - dw) / 2.0
                    dy = (wh - dh) / 2.0
                    painter.drawPixmap(
                        QRectF(dx, dy, dw, dh),
                        self._render_pixmap,
                        QRectF(0, 0, pw, ph),
                    )

            painter.restore()
            if self.show_border:
                border_c = (
                    QColor(255, 255, 255, 65) if self.theme == "dark" else QColor(20, 20, 20, 65)
                )
                painter.setPen(QPen(border_c, 1.2))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawPath(path)
        else:
            self.paint_widget_shell(painter)
            txt_rect = QRectF(18, self.height() * 0.43, self.width() - 36, 24)
            draw_dot_text(painter, "SIN FOTO", txt_rect, self.muted_color())

    def build_extra_menu(self, menu):
        pick_act = QAction("Cambiar imagen...", self)
        pick_act.triggered.connect(lambda: self.manager.pick_photo_for(self))
        menu.addAction(pick_act)

        if self.has_image():
            fit_act = QAction("Ajustar marco a la foto", self)
            fit_act.triggered.connect(lambda: self.manager.fit_frame_to_photo(self))
            menu.addAction(fit_act)

    def to_dict(self):
        d = super().to_dict()
        d["image_path"] = self.image_path
        d["grayscale"] = self.grayscale
        d["fill_mode"] = self.fill_mode
        d["zoom"] = self.zoom
        return d


class SystemStatsWidget(AngWidgetBase):
    widget_type = "system"
    display_name = "Sistema (RAM / Bat)"

    def __init__(self, manager, data=None):
        data = data or {}
        data.setdefault("w", 280)
        data.setdefault("h", 140)
        super().__init__(manager, data)
        self.ram_pct, self.bat_pct, self.charging = get_windows_stats()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._poll)
        self.timer.start(2500)

    def _poll(self):
        self.ram_pct, self.bat_pct, self.charging = get_windows_stats()
        self.update()

    def _draw_dot_bar(self, painter, x, y, w, pct, highlight_high=False):
        dots = 16
        step = w / dots
        dot_r = max(2.2, min(4.5, step * 0.22))
        filled = round((pct / 100.0) * dots)
        fg = self.fg_color()
        off = QColor(255, 255, 255, 35) if self.theme == "dark" else QColor(0, 0, 0, 35)
        painter.setPen(Qt.PenStyle.NoPen)
        for i in range(dots):
            if i < filled:
                is_alert = (highlight_high and pct >= 80) or (not highlight_high and pct <= 20)
                c = ACCENT_RED if is_alert else fg
            else:
                c = off
            painter.setBrush(QBrush(c))
            painter.drawEllipse(QPointF(x + i * step + step / 2.0, y), dot_r, dot_r)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.paint_widget_shell(painter)

        pad = max(14, int(self.width() * 0.07))
        w = self.width() - 2 * pad
        h = self.height()
        lbl_h = max(14, min(22, int(h * 0.14)))
        fg = self.fg_color()
        muted = self.muted_color()

        draw_dot_text(painter, f"RAM {self.ram_pct}%", QRectF(pad, h * 0.13, w, lbl_h), fg)
        self._draw_dot_bar(painter, pad, h * 0.37, w, self.ram_pct, highlight_high=True)

        if self.bat_pct is not None:
            label = f"BAT {self.bat_pct}%"
            draw_dot_text(
                painter,
                label,
                QRectF(pad, h * 0.56, w, lbl_h),
                ACCENT_RED if self.charging else muted,
            )
            self._draw_dot_bar(painter, pad, h * 0.80, w, self.bat_pct, highlight_high=False)
        else:
            draw_dot_text(painter, "PC AC ON", QRectF(pad, h * 0.62, w, lbl_h), muted)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(ACCENT_RED))
            painter.drawEllipse(QPointF(self.width() - pad - 5, h * 0.62 + lbl_h / 2.0), 4.0, 4.0)


class NoteWidget(AngWidgetBase):
    widget_type = "note"
    display_name = "Nota"

    def __init__(self, manager, data=None):
        data = data or {}
        data.setdefault("w", 270)
        data.setdefault("h", 210)
        super().__init__(manager, data)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 14, 18, 16)
        layout.setSpacing(8)

        top = QHBoxLayout()
        dot = QLabel("●")
        dot.setStyleSheet("color: #D71921; font-size: 11px; background: transparent;")
        self.hdr = QLabel("NOTAS")
        self.hdr.setStyleSheet(
            "font-family: 'Consolas'; font-size: 11px; letter-spacing: 2px; background: transparent;"
        )
        top.addWidget(dot)
        top.addWidget(self.hdr)
        top.addStretch()
        layout.addLayout(top)

        self.editor = QTextEdit()
        self.editor.setPlaceholderText("Escribe aqui...")
        self.editor.setPlainText(data.get("text", ""))
        self.editor.textChanged.connect(self.manager.schedule_save)
        layout.addWidget(self.editor)

        self.refresh_style()

    def refresh_style(self):
        fg = "#FFFFFF" if self.theme == "dark" else "#111111"
        sub = "rgba(255,255,255,0.65)" if self.theme == "dark" else "rgba(17,17,17,0.65)"
        self.hdr.setStyleSheet(
            f"color: {sub}; font-family: 'Consolas'; font-size: 11px; letter-spacing: 2px; background: transparent;"
        )
        self.editor.setStyleSheet(
            f"QTextEdit {{ background: transparent; color: {fg}; border: none; font-family: 'Segoe UI'; font-size: 13px; }}"
        )
        super().refresh_style()

    def to_dict(self):
        d = super().to_dict()
        d["text"] = self.editor.toPlainText()
        return d


WIDGET_MAP = {
    "dot_clock": DotClockWidget,
    "analog_clock": AnalogClockWidget,
    "photo": PhotoWidget,
    "system": SystemStatsWidget,
    "note": NoteWidget,
}


class AngWidgetsHub(QWidget):
    """Panel central de control de ang Widgets."""

    def __init__(self):
        super().__init__()
        self.widgets = []
        self.selected_widget = None
        self._updating_ui = False
        self._aspect_ratio = 1.0

        screen = QApplication.primaryScreen()
        if screen is not None:
            avail = screen.availableGeometry()
            self.max_w = max(1200, avail.width())
            self.max_h = max(900, avail.height())
        else:
            self.max_w, self.max_h = 1920, 1080

        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.timeout.connect(self.save_all)

        self.setWindowTitle("ang Widgets - Panel de Control")
        self.setMinimumSize(780, 560)
        self.resize(830, 620)
        self.setStyleSheet("""
            QWidget {
                background-color: #0B0C0E;
                color: #F4F4F5;
                font-family: 'Segoe UI';
            }
            QFrame#panel {
                background-color: #131519;
                border: 1px solid #23262E;
                border-radius: 16px;
            }
            QWidget#controls, QWidget#photoPanel {
                background: transparent;
            }
            QLabel, QCheckBox {
                background: transparent;
            }
            QListWidget {
                background-color: #0E1013;
                border: 1px solid #23262E;
                border-radius: 12px;
                padding: 6px;
                font-size: 13px;
            }
            QListWidget::item {
                padding: 9px 10px;
                border-radius: 8px;
                margin-bottom: 3px;
            }
            QListWidget::item:selected {
                background-color: #1F222A;
                border-left: 3px solid #D71921;
            }
            QPushButton {
                background-color: #1A1D24;
                color: #FFFFFF;
                border: 1px solid #2B2F3A;
                border-radius: 10px;
                padding: 8px 10px;
                font-size: 12px;
            }
            QPushButton:hover {
                border-color: #D71921;
                background-color: #232730;
            }
            QPushButton:disabled {
                color: #5C606C;
                border-color: #1F222A;
            }
            QPushButton#danger:hover {
                background-color: #D71921;
                border-color: #D71921;
            }
            QComboBox {
                background-color: #1A1D24;
                border: 1px solid #2B2F3A;
                border-radius: 8px;
                padding: 5px 10px;
            }
            QComboBox QAbstractItemView {
                background-color: #131519;
                color: #F4F4F5;
                border: 1px solid #2B2F3A;
                selection-background-color: #D71921;
                selection-color: #FFFFFF;
            }
            QSpinBox {
                background-color: #1A1D24;
                color: #FFFFFF;
                border: 1px solid #2B2F3A;
                border-radius: 6px;
                padding: 3px 6px;
                font-size: 12px;
                min-width: 68px;
            }
            QSlider::groove:horizontal {
                height: 4px;
                background: #272A34;
                border-radius: 2px;
            }
            QSlider::handle:horizontal {
                background: #D71921;
                width: 14px;
                height: 14px;
                margin: -5px 0;
                border-radius: 7px;
            }
            QCheckBox { spacing: 8px; font-size: 12px; }
        """)

        root = QHBoxLayout(self)
        root.setContentsMargins(18, 18, 18, 18)
        root.setSpacing(16)

        # --- COLUMNA IZQUIERDA: Logo, lista y creacion ---
        left = QVBoxLayout()
        left.setSpacing(10)

        brand_row = QHBoxLayout()
        brand_row.setSpacing(10)

        logo_lbl = QLabel()
        logo_path = resource_path("logo.png")
        if os.path.exists(logo_path):
            pix = QPixmap(logo_path).scaled(
                44,
                44,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            logo_lbl.setPixmap(pix)
            brand_row.addWidget(logo_lbl)

        brand = QLabel("ang WIDGETS")
        brand.setStyleSheet(
            "font-family: 'Segoe UI'; font-size: 16px; font-weight: bold; letter-spacing: 1px; color: #FFFFFF;"
        )
        brand_row.addWidget(brand)
        brand_row.addStretch()
        left.addLayout(brand_row)

        sub = QLabel("Tus widgets activos en el escritorio")
        sub.setStyleSheet("color: #8E929E; font-size: 11px;")
        left.addWidget(sub)

        self.list_ui = QListWidget()
        self.list_ui.currentRowChanged.connect(self._on_list_select)
        left.addWidget(self.list_ui, 1)

        add_label = QLabel("ANADIR NUEVO")
        add_label.setStyleSheet(
            "font-family: 'Consolas'; font-size: 10px; letter-spacing: 2px; color: #8E929E;"
        )
        left.addWidget(add_label)

        btn_grid_1 = QHBoxLayout()
        btn_grid_2 = QHBoxLayout()
        for row_layout, items in [
            (
                btn_grid_1,
                [("+ Reloj Dots", "dot_clock"), ("+ Analogico", "analog_clock"), ("+ Foto", "photo")],
            ),
            (btn_grid_2, [("+ Sistema", "system"), ("+ Nota", "note")]),
        ]:
            for txt, wtype in items:
                b = QPushButton(txt)
                b.clicked.connect(lambda checked=False, t=wtype: self.create_widget(t))
                row_layout.addWidget(b)
        left.addLayout(btn_grid_1)
        left.addLayout(btn_grid_2)

        self.autostart_chk = QCheckBox("Iniciar automaticamente con Windows 11")
        self.autostart_chk.setChecked(is_autostart_enabled())
        self.autostart_chk.toggled.connect(set_autostart)
        left.addWidget(self.autostart_chk)

        root.addLayout(left, 4)

        # --- COLUMNA DERECHA: Inspector desplazable en vivo ---
        self.inspector = QFrame()
        self.inspector.setObjectName("panel")
        ins_outer = QVBoxLayout(self.inspector)
        ins_outer.setContentsMargins(18, 16, 18, 16)
        ins_outer.setSpacing(10)

        self.ins_title = QLabel("Selecciona un widget")
        self.ins_title.setStyleSheet("font-size: 16px; font-weight: 600;")
        ins_outer.addWidget(self.ins_title)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("""
            QScrollArea { background: transparent; border: none; }
            QScrollBar:vertical { background: transparent; width: 6px; margin: 2px 0; }
            QScrollBar::handle:vertical { background: #2E323D; border-radius: 3px; min-height: 24px; }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; }
        """)
        scroll.viewport().setStyleSheet("background: transparent;")

        controls = QWidget()
        controls.setObjectName("controls")
        ins = QVBoxLayout(controls)
        ins.setContentsMargins(0, 2, 6, 4)
        ins.setSpacing(10)

        self.chk_visible = QCheckBox("Mostrar en el escritorio")
        self.chk_visible.toggled.connect(self._apply_inspector)
        ins.addWidget(self.chk_visible)

        self.chk_locked = QCheckBox("Bloquear posicion y tamano")
        self.chk_locked.toggled.connect(self._apply_inspector)
        ins.addWidget(self.chk_locked)

        # Tamano (Ancho / Alto) para cualquier widget
        size_hdr = QLabel("TAMANO DEL WIDGET")
        size_hdr.setStyleSheet(
            "font-family: 'Consolas'; font-size: 10px; letter-spacing: 2px; color: #8E929E; margin-top: 4px;"
        )
        ins.addWidget(size_hdr)

        row_w = QHBoxLayout()
        lbl_w = QLabel("Ancho")
        lbl_w.setFixedWidth(44)
        lbl_w.setStyleSheet("font-size: 12px; color: #D4D4D8;")
        self.sld_w = QSlider(Qt.Orientation.Horizontal)
        self.sld_w.setRange(MIN_WIDGET_W, self.max_w)
        self.sld_w.valueChanged.connect(lambda v: self._on_size_changed("w", v))
        self.spin_w = QSpinBox()
        self.spin_w.setRange(MIN_WIDGET_W, self.max_w)
        self.spin_w.setSuffix(" px")
        self.spin_w.valueChanged.connect(lambda v: self._on_size_changed("w", v))
        row_w.addWidget(lbl_w)
        row_w.addWidget(self.sld_w, 1)
        row_w.addWidget(self.spin_w)
        ins.addLayout(row_w)

        row_h = QHBoxLayout()
        lbl_h = QLabel("Alto")
        lbl_h.setFixedWidth(44)
        lbl_h.setStyleSheet("font-size: 12px; color: #D4D4D8;")
        self.sld_h = QSlider(Qt.Orientation.Horizontal)
        self.sld_h.setRange(MIN_WIDGET_H, self.max_h)
        self.sld_h.valueChanged.connect(lambda v: self._on_size_changed("h", v))
        self.spin_h = QSpinBox()
        self.spin_h.setRange(MIN_WIDGET_H, self.max_h)
        self.spin_h.setSuffix(" px")
        self.spin_h.valueChanged.connect(lambda v: self._on_size_changed("h", v))
        row_h.addWidget(lbl_h)
        row_h.addWidget(self.sld_h, 1)
        row_h.addWidget(self.spin_h)
        ins.addLayout(row_h)

        self.chk_keep_ratio = QCheckBox("Mantener proporcion al cambiar tamano")
        self.chk_keep_ratio.toggled.connect(self._on_keep_ratio_toggled)
        ins.addWidget(self.chk_keep_ratio)

        # Panel especifico para fotos
        self.photo_panel = QWidget()
        self.photo_panel.setObjectName("photoPanel")
        p_lay = QVBoxLayout(self.photo_panel)
        p_lay.setContentsMargins(0, 4, 0, 2)
        p_lay.setSpacing(8)

        photo_hdr = QLabel("OPCIONES DE FOTO")
        photo_hdr.setStyleSheet(
            "font-family: 'Consolas'; font-size: 10px; letter-spacing: 2px; color: #8E929E;"
        )
        p_lay.addWidget(photo_hdr)

        photo_btns = QHBoxLayout()
        self.btn_pick_photo = QPushButton("Cambiar imagen...")
        self.btn_pick_photo.clicked.connect(lambda: self.pick_photo_for(self.selected_widget))
        self.btn_fit_photo = QPushButton("Ajustar marco a la foto")
        self.btn_fit_photo.clicked.connect(lambda: self.fit_frame_to_photo(self.selected_widget))
        photo_btns.addWidget(self.btn_pick_photo)
        photo_btns.addWidget(self.btn_fit_photo)
        p_lay.addLayout(photo_btns)

        preset_grid = QGridLayout()
        preset_grid.setSpacing(6)
        self.preset_buttons = []
        for idx, (label, pw, ph) in enumerate(PHOTO_PRESETS):
            btn = QPushButton(label)
            btn.setStyleSheet("padding: 6px 4px; font-size: 11px;")
            btn.clicked.connect(lambda checked=False, w=pw, h=ph: self._apply_size_preset(w, h))
            preset_grid.addWidget(btn, 0, idx)
            self.preset_buttons.append(btn)
        p_lay.addLayout(preset_grid)

        self.cmb_fill_mode = QComboBox()
        self.cmb_fill_mode.addItems([
            "Rellenar marco (cover)",
            "Mostrar completa (contain)",
            "Ajustar exacto (stretch)",
        ])
        self.cmb_fill_mode.currentIndexChanged.connect(self._apply_inspector)
        p_lay.addWidget(self.cmb_fill_mode)

        self.lbl_zoom = QLabel("Zoom de la imagen: 100%")
        self.lbl_zoom.setStyleSheet("font-size: 12px; color: #D4D4D8;")
        p_lay.addWidget(self.lbl_zoom)
        self.sld_zoom = QSlider(Qt.Orientation.Horizontal)
        self.sld_zoom.setRange(100, 300)
        self.sld_zoom.valueChanged.connect(self._apply_inspector)
        p_lay.addWidget(self.sld_zoom)

        self.chk_grayscale = QCheckBox("Filtro Blanco y Negro")
        self.chk_grayscale.toggled.connect(self._apply_inspector)
        p_lay.addWidget(self.chk_grayscale)

        ins.addWidget(self.photo_panel)

        # Apariencia comun
        style_hdr = QLabel("APARIENCIA")
        style_hdr.setStyleSheet(
            "font-family: 'Consolas'; font-size: 10px; letter-spacing: 2px; color: #8E929E; margin-top: 4px;"
        )
        ins.addWidget(style_hdr)

        self.lbl_alpha = QLabel("Opacidad del cristal: 45% (0% = transparente total)")
        self.lbl_alpha.setStyleSheet("font-size: 12px; color: #D4D4D8;")
        ins.addWidget(self.lbl_alpha)
        self.sld_alpha = QSlider(Qt.Orientation.Horizontal)
        self.sld_alpha.setRange(0, 95)
        self.sld_alpha.valueChanged.connect(self._apply_inspector)
        ins.addWidget(self.sld_alpha)

        self.lbl_radius = QLabel("Redondeo de esquinas: 26 px")
        self.lbl_radius.setStyleSheet("font-size: 12px; color: #D4D4D8;")
        ins.addWidget(self.lbl_radius)
        self.sld_radius = QSlider(Qt.Orientation.Horizontal)
        self.sld_radius.setRange(0, 220)
        self.sld_radius.valueChanged.connect(self._apply_inspector)
        ins.addWidget(self.sld_radius)

        row_combos = QHBoxLayout()
        self.cmb_theme = QComboBox()
        self.cmb_theme.addItems(["Cristal Oscuro", "Cristal Claro"])
        self.cmb_theme.currentIndexChanged.connect(self._apply_inspector)

        self.cmb_layer = QComboBox()
        self.cmb_layer.addItems(["Fijo en escritorio", "Ventana normal", "Siempre encima"])
        self.cmb_layer.currentIndexChanged.connect(self._apply_inspector)

        row_combos.addWidget(self.cmb_theme)
        row_combos.addWidget(self.cmb_layer)
        ins.addLayout(row_combos)

        row_checks = QHBoxLayout()
        self.chk_border = QCheckBox("Borde fino")
        self.chk_border.toggled.connect(self._apply_inspector)
        self.chk_grid = QCheckBox("Trama punteada")
        self.chk_grid.toggled.connect(self._apply_inspector)
        row_checks.addWidget(self.chk_border)
        row_checks.addWidget(self.chk_grid)
        ins.addLayout(row_checks)

        self.chk_12h = QCheckBox("Formato 12 horas (AM/PM)")
        self.chk_12h.toggled.connect(self._apply_inspector)
        ins.addWidget(self.chk_12h)

        ins.addStretch()
        scroll.setWidget(controls)
        ins_outer.addWidget(scroll, 1)

        bottom_row = QHBoxLayout()
        self.btn_delete = QPushButton("Eliminar widget")
        self.btn_delete.setObjectName("danger")
        self.btn_delete.clicked.connect(self._delete_selected)

        btn_hide = QPushButton("Ocultar panel a bandeja")
        btn_hide.clicked.connect(self.hide)

        bottom_row.addWidget(self.btn_delete)
        bottom_row.addWidget(btn_hide)
        ins_outer.addLayout(bottom_row)

        root.addWidget(self.inspector, 6)

        self._setup_tray()
        self.load_all()
        if self.widgets:
            self.list_ui.setCurrentRow(0)
        else:
            self._load_inspector(None)

    def _setup_tray(self):
        icon_path = resource_path("logo.ico")
        fallback_png = resource_path("logo.png")
        if os.path.exists(icon_path):
            icon = QIcon(icon_path)
        elif os.path.exists(fallback_png):
            icon = QIcon(fallback_png)
        else:
            icon = self.style().standardIcon(QStyle.StandardPixmap.SP_DesktopIcon)

        self.setWindowIcon(icon)
        self.tray = QSystemTrayIcon(icon, self)
        self.tray.setToolTip("ang Widgets")

        menu = QMenu()
        menu.setStyleSheet(MENU_STYLE)
        act_open = QAction("Abrir panel de widgets", self)
        act_open.triggered.connect(self.show_hub)
        menu.addAction(act_open)

        menu.addSeparator()
        act_quit = QAction("Cerrar aplicacion", self)
        act_quit.triggered.connect(self.quit_app)
        menu.addAction(act_quit)

        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._on_tray)
        self.tray.show()

    def _on_tray(self, reason):
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self.show_hub()

    def show_hub(self):
        self.showNormal()
        self.activateWindow()

    def open_hub_for(self, widget):
        self.select_widget_in_hub(widget)
        self.show_hub()

    def closeEvent(self, event):
        event.ignore()
        self.hide()

    def create_widget(self, wtype, data=None):
        cls = WIDGET_MAP.get(wtype)
        if not cls:
            return
        is_new = data is None
        if is_new:
            off = (len(self.widgets) % 6) * 32
            data = {"x": 90 + off, "y": 90 + off}
            if wtype == "photo":
                pictures_dir = os.path.join(os.path.expanduser("~"), "Pictures")
                path, _ = QFileDialog.getOpenFileName(
                    self,
                    "Seleccionar imagen",
                    pictures_dir,
                    "Imagenes (*.png *.jpg *.jpeg *.webp *.bmp)",
                )
                if path:
                    data["image_path"] = path

        w = cls(self, data)
        if is_new and isinstance(w, PhotoWidget) and w.has_image():
            iw, ih = w.image_size()
            nw, nh = fit_size_for_photo(iw, ih, target_long=480, max_w=self.max_w, max_h=self.max_h)
            w.resize(nw, nh)

        if w.visible_state:
            w.show()
        self.widgets.append(w)
        self._rebuild_list()
        if is_new:
            self.list_ui.setCurrentRow(len(self.widgets) - 1)
            self.schedule_save()

    def remove_widget(self, widget):
        if widget in self.widgets:
            self.widgets.remove(widget)
            widget.close()
            widget.deleteLater()
            self._rebuild_list()
            if self.widgets:
                self.list_ui.setCurrentRow(0)
            else:
                self._load_inspector(None)
            self.schedule_save()

    def _delete_selected(self):
        if self.selected_widget:
            self.remove_widget(self.selected_widget)

    def _rebuild_list(self):
        self.list_ui.blockSignals(True)
        self.list_ui.clear()
        for w in self.widgets:
            status = "●" if w.visible_state else "○"
            item = QListWidgetItem(f"{status}  {w.title}")
            self.list_ui.addItem(item)
        self.list_ui.blockSignals(False)

    def select_widget_in_hub(self, widget):
        if widget in self.widgets:
            idx = self.widgets.index(widget)
            self.list_ui.setCurrentRow(idx)

    def sync_inspector_if_selected(self, widget):
        if widget is self.selected_widget:
            self._load_inspector(widget)

    def sync_size_if_selected(self, widget):
        if self._updating_ui or widget is not self.selected_widget:
            return
        self._updating_ui = True
        try:
            cw = max(MIN_WIDGET_W, min(widget.width(), self.max_w))
            ch = max(MIN_WIDGET_H, min(widget.height(), self.max_h))
            self.sld_w.setValue(cw)
            self.spin_w.setValue(cw)
            self.sld_h.setValue(ch)
            self.spin_h.setValue(ch)
            self._aspect_ratio = widget.width() / max(1, widget.height())
        finally:
            self._updating_ui = False

    def _on_list_select(self, row):
        w = self.widgets[row] if 0 <= row < len(self.widgets) else None
        self._load_inspector(w)

    def _load_inspector(self, w):
        self._updating_ui = True
        try:
            self.selected_widget = w
            has_w = w is not None

            for ctrl in [
                self.chk_visible,
                self.chk_locked,
                self.sld_w,
                self.spin_w,
                self.sld_h,
                self.spin_h,
                self.chk_keep_ratio,
                self.sld_alpha,
                self.sld_radius,
                self.cmb_theme,
                self.cmb_layer,
                self.chk_border,
                self.chk_grid,
                self.btn_delete,
            ]:
                ctrl.setEnabled(has_w)

            is_photo = isinstance(w, PhotoWidget)
            self.photo_panel.setVisible(is_photo)
            self.chk_12h.setVisible(isinstance(w, DotClockWidget))

            if not has_w:
                self.ins_title.setText("Crea o selecciona un widget")
                return

            self.ins_title.setText(w.title)
            self.chk_visible.setChecked(w.visible_state)
            self.chk_locked.setChecked(w.locked)

            cw = max(MIN_WIDGET_W, min(w.width(), self.max_w))
            ch = max(MIN_WIDGET_H, min(w.height(), self.max_h))
            self.sld_w.setValue(cw)
            self.spin_w.setValue(cw)
            self.sld_h.setValue(ch)
            self.spin_h.setValue(ch)
            self._aspect_ratio = w.width() / max(1, w.height())

            self.sld_alpha.setValue(w.bg_alpha)
            self.lbl_alpha.setText(f"Opacidad del cristal: {w.bg_alpha}% (0% = transparente total)")
            self.sld_radius.setValue(min(w.radius, self.sld_radius.maximum()))
            self.lbl_radius.setText(f"Redondeo de esquinas: {w.radius} px")
            self.cmb_theme.setCurrentIndex(0 if w.theme == "dark" else 1)
            layer_idx = {"desktop": 0, "normal": 1, "top": 2}.get(w.layer, 0)
            self.cmb_layer.setCurrentIndex(layer_idx)
            self.chk_border.setChecked(w.show_border)
            self.chk_grid.setChecked(w.show_dot_grid)

            if is_photo:
                self.btn_fit_photo.setEnabled(w.has_image())
                mode_idx = FILL_MODE_KEYS.index(w.fill_mode) if w.fill_mode in FILL_MODE_KEYS else 0
                self.cmb_fill_mode.setCurrentIndex(mode_idx)
                self.sld_zoom.setValue(w.zoom)
                self.lbl_zoom.setText(f"Zoom de la imagen: {w.zoom}%")
                self.chk_grayscale.setChecked(w.grayscale)
            if isinstance(w, DotClockWidget):
                self.chk_12h.setChecked(w.use_12h)
        finally:
            self._updating_ui = False

    def _on_keep_ratio_toggled(self, checked):
        if checked and self.selected_widget is not None:
            self._aspect_ratio = self.selected_widget.width() / max(1, self.selected_widget.height())

    def _on_size_changed(self, axis, value):
        if self._updating_ui or not self.selected_widget:
            return
        w = self.selected_widget
        self._updating_ui = True
        try:
            new_w = value if axis == "w" else w.width()
            new_h = value if axis == "h" else w.height()

            if self.chk_keep_ratio.isChecked() and self._aspect_ratio > 0:
                if axis == "w":
                    new_h = round(new_w / self._aspect_ratio)
                    if new_h < MIN_WIDGET_H:
                        new_h = MIN_WIDGET_H
                        new_w = round(new_h * self._aspect_ratio)
                    elif new_h > self.max_h:
                        new_h = self.max_h
                        new_w = round(new_h * self._aspect_ratio)
                else:
                    new_w = round(new_h * self._aspect_ratio)
                    if new_w < MIN_WIDGET_W:
                        new_w = MIN_WIDGET_W
                        new_h = round(new_w / self._aspect_ratio)
                    elif new_w > self.max_w:
                        new_w = self.max_w
                        new_h = round(new_w / self._aspect_ratio)

            new_w = max(MIN_WIDGET_W, min(new_w, self.max_w))
            new_h = max(MIN_WIDGET_H, min(new_h, self.max_h))

            self.sld_w.setValue(new_w)
            self.spin_w.setValue(new_w)
            self.sld_h.setValue(new_h)
            self.spin_h.setValue(new_h)

            w.resize(new_w, new_h)
            if not self.chk_keep_ratio.isChecked():
                self._aspect_ratio = new_w / max(1, new_h)
        finally:
            self._updating_ui = False
        self.schedule_save()

    def _apply_size_preset(self, pw, ph):
        w = self.selected_widget
        if not w:
            return
        nw = max(MIN_WIDGET_W, min(pw, self.max_w))
        nh = max(MIN_WIDGET_H, min(ph, self.max_h))
        self._updating_ui = True
        try:
            w.resize(nw, nh)
            self.sld_w.setValue(nw)
            self.spin_w.setValue(nw)
            self.sld_h.setValue(nh)
            self.spin_h.setValue(nh)
            self._aspect_ratio = nw / max(1, nh)
        finally:
            self._updating_ui = False
        self.schedule_save()

    def fit_frame_to_photo(self, widget):
        if not isinstance(widget, PhotoWidget) or not widget.has_image():
            return
        iw, ih = widget.image_size()
        target_long = max(widget.width(), widget.height())
        nw, nh = fit_size_for_photo(
            iw, ih, target_long=target_long, max_w=self.max_w, max_h=self.max_h
        )
        self._updating_ui = True
        try:
            widget.resize(nw, nh)
            if widget is self.selected_widget:
                self.sld_w.setValue(nw)
                self.spin_w.setValue(nw)
                self.sld_h.setValue(nh)
                self.spin_h.setValue(nh)
                self._aspect_ratio = nw / max(1, nh)
        finally:
            self._updating_ui = False
        self.schedule_save()

    def pick_photo_for(self, widget):
        if not isinstance(widget, PhotoWidget):
            return
        pictures_dir = os.path.join(os.path.expanduser("~"), "Pictures")
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Seleccionar imagen",
            pictures_dir,
            "Imagenes (*.png *.jpg *.jpeg *.webp *.bmp)",
        )
        if path:
            widget.load_image(path)
            if widget is self.selected_widget:
                self.btn_fit_photo.setEnabled(widget.has_image())
            self.schedule_save()

    def _apply_inspector(self):
        if self._updating_ui or not self.selected_widget:
            return
        w = self.selected_widget
        w.visible_state = self.chk_visible.isChecked()
        w.setVisible(w.visible_state)

        w.locked = self.chk_locked.isChecked()
        w.grip.setVisible(not w.locked)

        w.bg_alpha = self.sld_alpha.value()
        self.lbl_alpha.setText(f"Opacidad del cristal: {w.bg_alpha}% (0% = transparente total)")

        w.radius = self.sld_radius.value()
        self.lbl_radius.setText(f"Redondeo de esquinas: {w.radius} px")

        w.theme = "dark" if self.cmb_theme.currentIndex() == 0 else "light"
        new_layer = ["desktop", "normal", "top"][self.cmb_layer.currentIndex()]
        if new_layer != w.layer:
            w.layer = new_layer
            w.apply_window_flags(show_after=True)

        w.show_border = self.chk_border.isChecked()
        w.show_dot_grid = self.chk_grid.isChecked()

        if isinstance(w, PhotoWidget):
            w.fill_mode = FILL_MODE_KEYS[self.cmb_fill_mode.currentIndex()]
            w.zoom = self.sld_zoom.value()
            self.lbl_zoom.setText(f"Zoom de la imagen: {w.zoom}%")
            w.set_grayscale(self.chk_grayscale.isChecked())
        if isinstance(w, DotClockWidget):
            w.use_12h = self.chk_12h.isChecked()

        w.refresh_style()
        idx = self.widgets.index(w)
        self._rebuild_list()
        self.list_ui.blockSignals(True)
        self.list_ui.setCurrentRow(idx)
        self.list_ui.blockSignals(False)
        self.schedule_save()

    def schedule_save(self):
        self._save_timer.start(350)

    def save_all(self):
        tmp_path = CONFIG_PATH + ".tmp"
        try:
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump([w.to_dict() for w in self.widgets], f, ensure_ascii=False, indent=2)
            os.replace(tmp_path, CONFIG_PATH)
        except OSError:
            pass

    def load_all(self):
        source_path = CONFIG_PATH if os.path.exists(CONFIG_PATH) else LEGACY_CONFIG_PATH
        if os.path.exists(source_path):
            try:
                with open(source_path, "r", encoding="utf-8") as f:
                    items = json.load(f)
                for it in items:
                    self.create_widget(it.get("type"), it)
                if source_path == LEGACY_CONFIG_PATH:
                    self.save_all()
                return
            except (OSError, json.JSONDecodeError):
                pass

        # Configuracion inicial
        self.create_widget("dot_clock", {"x": 70, "y": 70, "w": 310, "h": 145, "bg_alpha": 35})
        self.create_widget("system", {"x": 70, "y": 230, "w": 310, "h": 140, "bg_alpha": 35})
        self.create_widget(
            "analog_clock", {"x": 400, "y": 70, "w": 200, "h": 200, "radius": 100, "bg_alpha": 35}
        )

    def quit_app(self):
        self.save_all()
        for w in list(self.widgets):
            w.close()
        self.tray.hide()
        QApplication.quit()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    hub = AngWidgetsHub()
    if "--minimized" not in sys.argv:
        hub.show()
    sys.exit(app.exec())