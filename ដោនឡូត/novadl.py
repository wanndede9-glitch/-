"""
NovaDL — Video Downloader  v3.0.0 Ultra Edition
A modern PyQt6 desktop application with dark glass-morphism design.

Requirements:
    pip install PyQt6 yt-dlp requests

Optional:
    pip install plyer   (for system toast notifications)

Run:
    python novadl.py
"""

import sys
import os
import re
import json
import time
import threading
import shutil
from pathlib import Path
from datetime import datetime
from typing import Optional
from urllib.request import Request, urlopen

# ─── PyQt6 imports ────────────────────────────────────────────────────────────
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QGridLayout, QLabel, QLineEdit, QPushButton, QComboBox, QCheckBox,
    QProgressBar, QScrollArea, QFrame, QFileDialog, QSizePolicy,
    QGraphicsDropShadowEffect, QSplitter, QStackedWidget, QToolButton,
    QStatusBar, QMenuBar, QMenu, QMessageBox, QDialog, QTextEdit,
    QSpacerItem, QSpinBox, QTabWidget, QListWidget, QListWidgetItem,
)
from PyQt6.QtCore import (
    Qt, QThread, pyqtSignal, QTimer, QPropertyAnimation,
    QEasingCurve, QSize, QPoint, QPointF, QRect, QRectF, pyqtProperty,
    QObject,
)
from PyQt6.QtGui import (
    QColor, QPainter, QPen, QBrush, QLinearGradient, QRadialGradient,
    QFont, QFontDatabase, QPalette, QPixmap, QIcon, QPainterPath,
    QPolygonF, QConicalGradient, QAction, QFontMetrics,
)

# ─── yt-dlp (optional, graceful fallback) ─────────────────────────────────────
try:
    import yt_dlp
    HAS_YTDLP = True
except ImportError:
    HAS_YTDLP = False

# ─── Requests (optional) ──────────────────────────────────────────────────────
try:
    import requests
    HAS_REQUESTS = True
except ImportError:
    HAS_REQUESTS = False

# ─── Plyer (optional — system toast notifications) ────────────────────────────
try:
    from plyer import notification as _plyer_notify
    HAS_PLYER = True
except ImportError:
    HAS_PLYER = False

HAS_FFMPEG = shutil.which("ffmpeg") is not None


# ══════════════════════════════════════════════════════════════════════════════
#  THEME  ─  All colours / fonts / sizes live here
# ══════════════════════════════════════════════════════════════════════════════
class Theme:
    # Backgrounds
    BG_DEEP   = QColor("#05050f")
    BG_MID    = QColor("#0d0d1f")
    BG_CARD   = QColor(20, 20, 40, 160)
    BG_INPUT  = QColor(255, 255, 255, 14)
    BG_HOVER  = QColor(255, 255, 255, 22)

    # Borders
    BORDER    = QColor(255, 255, 255, 20)
    BORDER_HI = QColor(0, 212, 255, 90)

    # Accents
    CYAN      = QColor("#00d4ff")
    GREEN     = QColor("#00ff88")
    YELLOW    = QColor("#ffaa00")
    RED       = QColor("#ff4444")
    PURPLE    = QColor("#9b59ff")
    PINK      = QColor("#ff6ec7")
    ORANGE    = QColor("#ff8c42")

    # Text
    TEXT_1    = QColor("#f0f4ff")
    TEXT_2    = QColor(240, 244, 255, 140)
    TEXT_3    = QColor(240, 244, 255, 75)

    # Radius
    R_SM = 8
    R_MD = 12
    R_LG = 16

    # Fonts
    FONT_SANS = "Segoe UI"
    FONT_MONO = "Consolas"

    @staticmethod
    def gradient_primary(rect: QRectF) -> QLinearGradient:
        g = QLinearGradient(rect.topLeft(), rect.topRight())
        g.setColorAt(0.0, Theme.CYAN)
        g.setColorAt(1.0, Theme.GREEN)
        return g

    @staticmethod
    def gradient_bg(rect: QRectF) -> QLinearGradient:
        g = QLinearGradient(rect.topLeft(), rect.bottomRight())
        g.setColorAt(0.0, QColor("#0a0a1a"))
        g.setColorAt(0.5, QColor("#0d0d22"))
        g.setColorAt(1.0, QColor("#1a1a2e"))
        return g


# ══════════════════════════════════════════════════════════════════════════════
#  HELPERS — tiny widget builders
# ══════════════════════════════════════════════════════════════════════════════
def make_label(text: str, size: int = 11, bold: bool = False,
               color: QColor = None, mono: bool = False) -> QLabel:
    lbl = QLabel(text)
    font = QFont(Theme.FONT_MONO if mono else Theme.FONT_SANS, size)
    font.setBold(bold)
    lbl.setFont(font)
    c = color or Theme.TEXT_1
    lbl.setStyleSheet(f"color: rgba({c.red()},{c.green()},{c.blue()},{c.alpha()}); background: transparent;")
    return lbl


def make_sep(vertical: bool = False) -> QFrame:
    sep = QFrame()
    sep.setFrameShape(QFrame.Shape.VLine if vertical else QFrame.Shape.HLine)
    c = Theme.BORDER
    sep.setStyleSheet(f"color: rgba({c.red()},{c.green()},{c.blue()},40);")
    return sep


def elide_text(text: str, font: QFont, width: int) -> str:
    """Return text shortened to fit the available painted width."""
    if width <= 0:
        return ""
    return QFontMetrics(font).elidedText(str(text), Qt.TextElideMode.ElideRight, width)


# ══════════════════════════════════════════════════════════════════════════════
#  CUSTOM WIDGETS
# ══════════════════════════════════════════════════════════════════════════════

# ── Background canvas ────────────────────────────────────────────────────────
class BgCanvas(QWidget):
    """Paints the deep-space gradient + atmosphere glows behind everything."""
    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect())

        # Base gradient
        g = QLinearGradient(r.topLeft(), r.bottomRight())
        g.setColorAt(0.0, QColor("#0a0a1a"))
        g.setColorAt(0.5, QColor("#0d0d22"))
        g.setColorAt(1.0, QColor("#1a1a2e"))
        p.fillRect(r, g)

        # Cyan glow top-left
        rg1 = QRadialGradient(r.width() * 0.15, r.height() * 0.2,
                               r.width() * 0.5)
        rg1.setColorAt(0.0, QColor(0, 212, 255, 18))
        rg1.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.fillRect(r, rg1)

        # Green glow bottom-right
        rg2 = QRadialGradient(r.width() * 0.85, r.height() * 0.8,
                               r.width() * 0.4)
        rg2.setColorAt(0.0, QColor(0, 255, 136, 12))
        rg2.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.fillRect(r, rg2)
        p.end()


# ── Glass card ───────────────────────────────────────────────────────────────
class GlassCard(QFrame):
    """A card with a translucent glass background and subtle border."""
    def __init__(self, parent=None, radius: int = Theme.R_MD,
                 accent: QColor = None):
        super().__init__(parent)
        self._radius = radius
        self._accent = accent
        self.setObjectName("GlassCard")
        # Prevent Qt stylesheet from overriding our custom paintEvent background
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)

        # Fill
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(Theme.BG_CARD)
        p.drawRoundedRect(r, self._radius, self._radius)

        # Border
        bc = self._accent or Theme.BORDER
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(bc, 1.0))
        p.drawRoundedRect(r, self._radius, self._radius)
        p.end()


# ── Accent button ─────────────────────────────────────────────────────────────
class AccentButton(QPushButton):
    """Cyan→Green gradient button with glow."""
    def __init__(self, text: str, parent=None, small: bool = False):
        super().__init__(text, parent)
        self._small = small
        self._hover = False
        h = 34 if small else 42
        self.setMinimumHeight(h)
        self.setMaximumHeight(h)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        f = QFont(Theme.FONT_SANS, 10 if small else 12)
        f.setBold(True)
        self.setFont(f)
        self.setFlat(True)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setSizePolicy(QSizePolicy.Policy.MinimumExpanding, QSizePolicy.Policy.Fixed)

    def enterEvent(self, e):
        self._hover = True; self.update()
    def leaveEvent(self, e):
        self._hover = False; self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)

        g = QLinearGradient(r.left(), 0, r.right(), 0)
        g.setColorAt(0.0, Theme.CYAN)
        g.setColorAt(1.0, Theme.GREEN)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(g)
        p.drawRoundedRect(r, Theme.R_SM, Theme.R_SM)

        # Hover shimmer overlay
        if self._hover:
            p.setBrush(QColor(255, 255, 255, 30))
            p.drawRoundedRect(r, Theme.R_SM, Theme.R_SM)

        # Text
        p.setPen(QColor("#000000"))
        f = QFont(Theme.FONT_SANS, 10 if self._small else 12)
        f.setBold(True)
        p.setFont(f)
        text_r = r.adjusted(10, 0, -10, 0)
        p.drawText(text_r, Qt.AlignmentFlag.AlignCenter,
                   elide_text(self.text(), f, int(text_r.width())))
        p.end()


# ── Ghost button ──────────────────────────────────────────────────────────────
class GhostButton(QPushButton):
    def __init__(self, text: str, parent=None, color: QColor = None):
        super().__init__(text, parent)
        self._hover = False
        self._color = color or Theme.TEXT_2
        self.setMinimumHeight(30)
        self.setMaximumHeight(34)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        f = QFont(Theme.FONT_SANS, 9)
        f.setBold(True)
        self.setFont(f)
        self.setFlat(True)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setSizePolicy(QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)

    def enterEvent(self, e): self._hover = True;  self.update()
    def leaveEvent(self, e): self._hover = False; self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        bg = QColor(255, 255, 255, 30 if self._hover else 12)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(bg)
        p.drawRoundedRect(r, Theme.R_SM, Theme.R_SM)
        p.setPen(QPen(Theme.BORDER, 1.0))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(r, Theme.R_SM, Theme.R_SM)
        c = Theme.TEXT_1 if self._hover else self._color
        p.setPen(c)
        f = QFont(Theme.FONT_SANS, 9)
        f.setBold(True)
        p.setFont(f)
        text_r = r.adjusted(8, 0, -8, 0)
        p.drawText(text_r, Qt.AlignmentFlag.AlignCenter,
                   elide_text(self.text(), f, int(text_r.width())))
        p.end()


# ── Toast notification (in-app slide-up) ─────────────────────────────────────
class ToastNotification(QWidget):
    """Floating bottom-right toast that slides in and auto-dismisses."""
    def __init__(self, parent: QWidget, message: str,
                 icon: str = "✓", color: QColor = None, duration: int = 3500):
        super().__init__(parent)   # proper child widget — no SubWindow
        self._color = color or Theme.GREEN
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedSize(320, 52)
        self.raise_()              # always on top of siblings

        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 0, 14, 0)
        lay.setSpacing(10)

        ico_lbl = QLabel(icon)
        ico_lbl.setFont(QFont(Theme.FONT_SANS, 16))
        c = self._color
        ico_lbl.setStyleSheet(
            f"color: rgba({c.red()},{c.green()},{c.blue()},255);"
            "background: transparent;")
        lay.addWidget(ico_lbl)

        msg_lbl = QLabel(message)
        msg_lbl.setFont(QFont(Theme.FONT_SANS, 10))
        msg_lbl.setWordWrap(True)
        msg_lbl.setStyleSheet(
            "color: rgba(240,244,255,230); background: transparent;")
        lay.addWidget(msg_lbl, 1)

        self._opacity = 0.0
        self._step = 0
        self._reposition()
        self.hide()  # start hidden; _animate_in will show gradually

        self._anim_timer = QTimer(self)
        self._anim_timer.timeout.connect(self._animate_in)
        self._anim_timer.start(12)

        QTimer.singleShot(duration, self._dismiss)

    def _reposition(self):
        if self.parent():
            pw = self.parent().width()
            ph = self.parent().height()
            # stack multiple toasts: count existing siblings
            siblings = [c for c in self.parent().children()
                        if isinstance(c, ToastNotification) and c is not self]
            offset = len(siblings) * (self.height() + 8)
            self.move(pw - self.width() - 18,
                      ph - self.height() - 36 - offset)

    def _animate_in(self):
        self._step += 1
        self._opacity = min(1.0, self._step / 18)
        self.setWindowOpacity(self._opacity)  # works on top-level; use style otherwise
        # For child widget opacity we use GraphicsEffect
        self.show()
        if self._step >= 18:
            self._anim_timer.stop()

    def _dismiss(self):
        self._fade_timer = QTimer(self)
        self._fade_step = 0
        self._fade_timer.timeout.connect(self._fade_out)
        self._fade_timer.start(20)

    def _fade_out(self):
        self._fade_step += 1
        alpha = max(0, 255 - int(255 * self._fade_step / 15))
        self.setStyleSheet(f"opacity: {alpha};")
        if self._fade_step >= 15:
            self._fade_timer.stop()
            self.hide()
            self.deleteLater()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        c = self._color
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(12, 14, 28, 240))
        p.drawRoundedRect(r, Theme.R_MD, Theme.R_MD)
        p.setPen(QPen(QColor(c.red(), c.green(), c.blue(), 90), 1.2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(r, Theme.R_MD, Theme.R_MD)
        # Accent left bar
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(c.red(), c.green(), c.blue(), 200))
        p.drawRoundedRect(QRectF(r.left(), r.top() + 8, 3, r.height() - 16), 2, 2)
        p.end()


def show_toast(parent: QWidget, message: str, icon: str = "✓",
               color: QColor = None, duration: int = 3500):
    """Helper — create and show a ToastNotification on parent."""
    t = ToastNotification(parent, message, icon, color, duration)
    t._reposition()
    t.show()
    return t


# ── History manager ───────────────────────────────────────────────────────────
class HistoryManager:
    """Loads/saves download history to a JSON file next to this script."""
    _PATH = Path(__file__).parent / "novadl_history.json"
    _MAX  = 500   # keep last 500 entries

    def __init__(self):
        self._items: list[dict] = []
        self._load()

    def _load(self):
        try:
            if self._PATH.exists():
                with open(self._PATH, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    self._items = data if isinstance(data, list) else []
        except Exception:
            self._items = []

    def _save(self):
        try:
            with open(self._PATH, "w", encoding="utf-8") as f:
                json.dump(self._items[-self._MAX:], f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def add(self, title: str, url: str, quality: str, fmt: str, filepath: str):
        self._items.append({
            "title":    title,
            "url":      url,
            "quality":  quality,
            "format":   fmt,
            "filepath": filepath,
            "date":     datetime.now().strftime("%Y-%m-%d %H:%M"),
        })
        self._save()

    def all(self) -> list[dict]:
        return list(reversed(self._items))

    def clear(self):
        self._items = []
        self._save()


# ── Custom line edit ──────────────────────────────────────────────────────────
class DarkLineEdit(QLineEdit):
    def __init__(self, placeholder: str = "", parent=None, mono: bool = False):
        super().__init__(parent)
        self.setPlaceholderText(placeholder)
        f = QFont(Theme.FONT_MONO if mono else Theme.FONT_SANS, 10)
        self.setFont(f)
        self.setStyleSheet(f"""
            QLineEdit {{
                background: rgba(255,255,255,14);
                border: 1px solid rgba(255,255,255,20);
                border-radius: {Theme.R_SM}px;
                color: rgb(240,244,255);
                padding: 6px 10px;
                selection-background-color: rgba(0,212,255,80);
            }}
            QLineEdit:focus {{
                border: 1px solid rgba(0,212,255,90);
                background: rgba(255,255,255,18);
            }}
            QLineEdit::placeholder {{
                color: rgba(240,244,255,70);
            }}
        """)


# ── Custom combo box ──────────────────────────────────────────────────────────
COMBO_SS = f"""
    QComboBox {{
        background: rgba(255,255,255,14);
        border: 1px solid rgba(255,255,255,20);
        border-radius: {Theme.R_SM}px;
        color: rgb(240,244,255);
        padding: 5px 10px;
        min-height: 22px;
        font-family: Consolas; font-size: 10pt;
    }}
    QComboBox:focus {{ border: 1px solid rgba(0,212,255,90); }}
    QComboBox::drop-down {{
        border: none; width: 24px;
    }}
    QComboBox::down-arrow {{
        image: none;
        border-left: 4px solid transparent;
        border-right: 4px solid transparent;
        border-top: 5px solid rgba(240,244,255,120);
        margin-right: 8px;
    }}
    QComboBox QAbstractItemView {{
        background: #1a1a2e;
        border: 1px solid rgba(255,255,255,30);
        border-radius: 8px;
        color: rgb(240,244,255);
        selection-background-color: rgba(0,212,255,60);
        padding: 4px;
    }}
"""


# ── Gradient progress bar ─────────────────────────────────────────────────────
class GradientProgressBar(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._value = 0
        self._completed = False
        self.setFixedHeight(5)
        self._anim_offset = 0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(30)

    def setValue(self, v: int):
        self._value = max(0, min(100, v))
        self._completed = (v >= 100)
        self.update()

    def _tick(self):
        if not self._completed:
            self._anim_offset = (self._anim_offset + 2) % 60
            self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect())

        # Track
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 18))
        p.drawRoundedRect(r, 2.5, 2.5)

        if self._value > 0:
            fill_w = r.width() * self._value / 100
            fr = QRectF(r.left(), r.top(), fill_w, r.height())

            if self._completed:
                p.setBrush(Theme.GREEN)
            else:
                g = QLinearGradient(fr.left(), 0, fr.right(), 0)
                g.setColorAt(0.0, Theme.CYAN)
                g.setColorAt(1.0, Theme.GREEN)
                p.setBrush(g)
            p.drawRoundedRect(fr, 2.5, 2.5)

            # Shimmer
            if not self._completed and fill_w > 20:
                p.setBrush(QColor(255, 255, 255, 50))
                sx = fr.left() + self._anim_offset - 20
                sr = QRectF(sx, r.top(), 18, r.height())
                # clip to fill
                if sr.right() <= fr.right():
                    p.drawRoundedRect(sr, 2, 2)
        p.end()


# ── Speed mini-chart ──────────────────────────────────────────────────────────
class SpeedChart(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._samples = [0.0] * 30
        self._max = 1.0
        self.setMinimumHeight(52)

    def push(self, value: float):
        self._samples.append(value)
        if len(self._samples) > 30:
            self._samples.pop(0)
        self._max = max(self._samples) or 1.0
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(0, 4, 0, -2)
        n = len(self._samples)
        if n < 2:
            p.end(); return

        # Build path
        step = r.width() / (n - 1)
        pts = []
        for i, v in enumerate(self._samples):
            x = r.left() + i * step
            y = r.bottom() - (v / self._max) * r.height() * 0.85
            pts.append(QPointF(x, y))

        path = QPainterPath()
        path.moveTo(pts[0])
        for i in range(1, len(pts)):
            c1x = (pts[i-1].x() + pts[i].x()) / 2
            path.cubicTo(c1x, pts[i-1].y(), c1x, pts[i].y(), pts[i].x(), pts[i].y())

        # Area fill
        area = QPainterPath(path)
        area.lineTo(r.right(), r.bottom())
        area.lineTo(r.left(), r.bottom())
        area.closeSubpath()
        g = QLinearGradient(0, r.top(), 0, r.bottom())
        g.setColorAt(0.0, QColor(0, 212, 255, 80))
        g.setColorAt(1.0, QColor(0, 212, 255, 4))
        p.fillPath(area, g)

        # Line
        p.setPen(QPen(Theme.CYAN, 1.8, Qt.PenStyle.SolidLine,
                       Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)

        # Tip dot
        tip = pts[-1]
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(Theme.CYAN)
        p.drawEllipse(tip, 3, 3)
        p.end()


# ══════════════════════════════════════════════════════════════════════════════
#  DOWNLOAD ITEM WIDGET
# ══════════════════════════════════════════════════════════════════════════════
class DownloadItemWidget(QFrame):
    pause_clicked  = pyqtSignal(str)
    cancel_clicked = pyqtSignal(str)
    open_clicked   = pyqtSignal(str)
    retry_clicked  = pyqtSignal(str)   # NEW v3.0

    def __init__(self, dl_id: str, title: str, quality: str, path: str,
                 parent=None):
        super().__init__(parent)
        self.dl_id   = dl_id
        self._title  = title
        self._quality = quality
        self._path   = path
        self._pct    = 0
        self._done   = False
        self._failed = False
        self._paused = False
        self._speed  = ""
        self._eta    = ""
        self._size   = ""
        self._total  = ""
        self._raw_title = title
        self._status_override = None
        self._build()

    def _build(self):
        self.setObjectName("DLItem")
        self.setStyleSheet("""
            QFrame#DLItem {
                background: rgba(255,255,255,8);
                border: 1px solid rgba(255,255,255,18);
                border-radius: 10px;
            }
            QFrame#DLItem:hover {
                background: rgba(255,255,255,12);
                border: 1px solid rgba(255,255,255,28);
            }
        """)
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 10, 12, 10)
        root.setSpacing(6)

        # Top row: title + badge + actions
        top = QHBoxLayout(); top.setSpacing(8)

        self._title_lbl = make_label(self._title, 10, True)
        self._title_lbl.setWordWrap(False)
        self._title_lbl.setMinimumWidth(0)
        self._title_lbl.setToolTip(self._title)
        self._title_lbl.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        top.addWidget(self._title_lbl)

        self._badge = make_label(self._quality, 8, True,
                                  Theme.CYAN if not self._done else Theme.GREEN,
                                  mono=True)
        self._badge.setMinimumWidth(74)
        self._badge.setStyleSheet(f"""
            color: rgb(0,212,255); background: rgba(0,212,255,20);
            border: 1px solid rgba(0,212,255,50); border-radius: 4px;
            padding: 1px 6px;
        """)
        top.addWidget(self._badge)

        self._pause_btn = GhostButton("⏸")
        self._pause_btn.setFixedSize(26, 26)
        self._pause_btn.clicked.connect(lambda: self.pause_clicked.emit(self.dl_id))
        top.addWidget(self._pause_btn)

        self._cancel_btn = GhostButton("✕", color=Theme.RED)
        self._cancel_btn.setFixedSize(26, 26)
        self._cancel_btn.clicked.connect(lambda: self.cancel_clicked.emit(self.dl_id))
        top.addWidget(self._cancel_btn)

        root.addLayout(top)

        # Progress bar
        self._bar = GradientProgressBar()
        root.addWidget(self._bar)

        # Stats row
        stats = QHBoxLayout(); stats.setSpacing(6)
        self._pct_lbl   = make_label("0%", 9, True, Theme.CYAN, mono=True)
        self._size_lbl  = make_label("—", 9, mono=True, color=Theme.TEXT_3)
        self._speed_lbl = make_label("—", 9, True, Theme.YELLOW, mono=True)
        self._eta_lbl   = make_label("—", 9, mono=True, color=Theme.TEXT_3)
        for lbl in [self._size_lbl, self._speed_lbl, self._eta_lbl]:
            lbl.setMinimumWidth(0)
            lbl.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        stats.addWidget(self._pct_lbl)
        stats.addWidget(make_label("·", 9, color=Theme.TEXT_3))
        stats.addWidget(self._size_lbl)
        stats.addWidget(make_label("·", 9, color=Theme.TEXT_3))
        stats.addWidget(self._speed_lbl)
        stats.addWidget(make_label("·", 9, color=Theme.TEXT_3))
        stats.addWidget(self._eta_lbl)
        stats.addStretch()
        root.addLayout(stats)

    # ── public API ──────────────────────────────────────────────────────────
    def update_progress(self, pct: int, downloaded: str, total: str,
                         speed: str, eta: str):
        self._pct = pct
        self._eta = eta
        self._size = f"{downloaded} / {total}"
        self._speed = speed
        self._status_override = None
        self._bar.setValue(pct)
        self._pct_lbl.setText(f"{pct}%")
        self._refresh_elided_texts()

    def mark_complete(self, path: str = ""):
        self._done = True
        self._failed = False
        self._path = path or self._path
        self._bar.setValue(100)
        self._pct_lbl.setText("100%")
        self._speed_lbl.setText("")
        self._eta_lbl.setText("Completed ✓")
        self._status_override = "Completed ✓"
        self._eta_lbl.setStyleSheet(f"color: rgb(0,255,136); background: transparent;")
        self._badge.setStyleSheet("""
            color: rgb(0,255,136); background: rgba(0,255,136,20);
            border: 1px solid rgba(0,255,136,50); border-radius: 4px;
            padding: 1px 6px;
        """)
        self._badge.setText("✓ DONE")
        # swap pause→open
        self._pause_btn.setText("📂")
        try:
            self._pause_btn.clicked.disconnect()
        except Exception:
            pass
        self._pause_btn.clicked.connect(lambda: self.open_clicked.emit(self._path))

    def mark_cancelled(self):
        self._failed = True
        self._eta_lbl.setText("Cancelled")
        self._status_override = "Cancelled"
        self._eta_lbl.setStyleSheet("color: rgb(255,170,0); background:transparent;")
        self._badge.setStyleSheet("""
            color: rgb(255,170,0); background: rgba(255,170,0,20);
            border: 1px solid rgba(255,170,0,50); border-radius: 4px;
            padding: 1px 6px;
        """)
        self._badge.setText("CANCELLED")
        self._pause_btn.setEnabled(False)
        self._cancel_btn.setEnabled(False)

    def set_paused(self, paused: bool):
        self._paused = paused
        self._pause_btn.setText("▶" if paused else "⏸")
        self._status_override = "Paused" if paused else None
        self._refresh_elided_texts()

    def mark_error(self, msg: str):
        self._failed = True
        self._eta_lbl.setText(f"Error: {msg[:40]}")
        self._status_override = f"Error: {msg[:80]}"
        self._eta_lbl.setStyleSheet("color: rgb(255,68,68); background:transparent;")
        self._badge.setStyleSheet("""
            color: rgb(255,68,68); background: rgba(255,68,68,20);
            border: 1px solid rgba(255,68,68,50); border-radius: 4px;
            padding: 1px 6px;
        """)
        self._badge.setText("✕ ERROR")
        # Swap cancel btn -> retry
        self._cancel_btn.setText("↺")
        self._cancel_btn.setToolTip("Retry")
        try:
            self._cancel_btn.clicked.disconnect()
        except Exception:
            pass
        self._cancel_btn.clicked.connect(lambda: self.retry_clicked.emit(self.dl_id))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._refresh_elided_texts()

    def _refresh_elided_texts(self):
        self._title_lbl.setText(
            elide_text(self._raw_title, self._title_lbl.font(),
                       max(40, self._title_lbl.width() - 4)))
        self._size_lbl.setText(
            elide_text(self._size or "—", self._size_lbl.font(),
                       max(32, self._size_lbl.width() - 4)))
        self._speed_lbl.setText(
            elide_text(self._speed or "—", self._speed_lbl.font(),
                       max(32, self._speed_lbl.width() - 4)))
        eta_text = self._status_override or (f"ETA {self._eta}" if self._eta else "—")
        self._eta_lbl.setText(
            elide_text(eta_text, self._eta_lbl.font(),
                       max(32, self._eta_lbl.width() - 4)))


# ══════════════════════════════════════════════════════════════════════════════
#  DOWNLOAD WORKER THREAD
# ══════════════════════════════════════════════════════════════════════════════
class DownloadWorker(QThread):
    progress = pyqtSignal(str, int, str, str, str, str)   # id, pct, dl, tot, spd, eta
    finished = pyqtSignal(str, str)                        # id, filepath
    error    = pyqtSignal(str, str)                        # id, message
    info_ready = pyqtSignal(dict)                          # video metadata

    def __init__(self, dl_id: str, url: str, quality: str, fmt: str,
                 save_dir: str, options: dict, parent=None):
        super().__init__(parent)
        self.dl_id    = dl_id
        self.url      = url
        self.quality  = quality
        self.fmt      = fmt
        self.save_dir = save_dir
        self.options  = options
        self._cancel  = False
        self._pause   = False

    def cancel(self): self._cancel = True
    def toggle_pause(self):
        self._pause = not self._pause
        return self._pause
    def set_paused(self, paused: bool):
        self._pause = paused
    def is_paused(self) -> bool:
        return self._pause

    def run(self):
        if not HAS_YTDLP:
            self.error.emit(self.dl_id, "yt-dlp not installed. Run: pip install yt-dlp")
            return
        try:
            Path(self.save_dir).mkdir(parents=True, exist_ok=True)
        except Exception as e:
            self.error.emit(self.dl_id, f"Cannot create save folder: {e}")
            return

        height_map = {
            "4K (2160p)": 2160, "1440p (2K)": 1440,
            "1080p (Full HD)": 1080, "720p (HD)": 720,
            "480p (SD)": 480, "360p": 360, "Audio Only": 0,
        }
        h = height_map.get(self.quality, 1080)

        # ── Audio-only extraction formats ─────────────────────────────────────
        AUDIO_FMTS = {"MP3", "AAC", "FLAC", "WAV", "OPUS"}
        is_audio_fmt = self.fmt in AUDIO_FMTS or h == 0

        if is_audio_fmt:
            if not HAS_FFMPEG:
                self.error.emit(self.dl_id, "FFmpeg is required for audio extraction.")
                return
            fmt_str = "bestaudio/best"
        elif HAS_FFMPEG:
            fmt_str = f"bestvideo[height<={h}]+bestaudio/best[height<={h}]/best"
        else:
            fmt_str = f"best[height<={h}]/best"

        # Video container map
        video_ext_map = {"MP4": "mp4", "MKV": "mkv", "WEBM": "webm", "AVI": "avi"}
        # Audio format map -> preferred codec
        audio_codec_map = {
            "MP3":  "mp3",
            "AAC":  "aac",
            "FLAC": "flac",
            "WAV":  "wav",
            "OPUS": "opus",
        }
        if is_audio_fmt:
            ext = audio_codec_map.get(self.fmt, "mp3")
        else:
            ext = video_ext_map.get(self.fmt, "mp4")

        outtmpl = str(Path(self.save_dir) / "%(title)s.%(ext)s")

        def progress_hook(d):
            if self._cancel:
                raise Exception("Cancelled by user")
            while self._pause:
                time.sleep(0.2)
                if self._cancel:
                    raise Exception("Cancelled by user")

            if d["status"] == "downloading":
                pct_raw = d.get("_percent_str", "0%").strip().replace("%", "")
                try: pct = int(float(pct_raw))
                except: pct = 0

                dl   = d.get("_downloaded_bytes_str", "—").strip()
                tot  = d.get("_total_bytes_str", d.get("_total_bytes_estimate_str", "?")).strip()
                spd  = d.get("_speed_str", "—").strip()
                eta  = d.get("_eta_str", "—").strip()
                self.progress.emit(self.dl_id, pct, dl, tot, spd, eta)

            elif d["status"] == "finished":
                self.progress.emit(self.dl_id, 100, "", "", "", "")

        ydl_opts = {
            "format": fmt_str,
            "outtmpl": outtmpl,
            "progress_hooks": [progress_hook],
            "quiet": True,
            "no_warnings": True,
            "merge_output_format": ext if not is_audio_fmt else None,
            "writethumbnail": self.options.get("embed_thumb", False) and HAS_FFMPEG,
            "writeinfojson": self.options.get("metadata_file", False),
            "writedescription": self.options.get("metadata_file", False),
            "postprocessors": [],
        }
        # Remove None values
        ydl_opts = {k: v for k, v in ydl_opts.items() if v is not None}
        if "merge_output_format" not in ydl_opts:
            ydl_opts["postprocessors"] = []

        # ── Audio extraction postprocessor ────────────────────────────────────
        if is_audio_fmt:
            ydl_opts["postprocessors"].append({
                "key": "FFmpegExtractAudio",
                "preferredcodec": ext,
                "preferredquality": "320" if ext == "mp3" else "0",
            })

        if self.options.get("subtitles", False):
            sub_fmt = self.options.get("subtitle_format", "srt").lower()
            ydl_opts.update({
                "writesubtitles": True,
                "writeautomaticsub": True,
                "subtitleslangs": self.options.get("subtitle_langs", ["en"]),
                "subtitlesformat": "best" if sub_fmt == "srt" else f"{sub_fmt}/best",
            })
            if sub_fmt == "srt" and HAS_FFMPEG:
                ydl_opts["postprocessors"].append({
                    "key": "FFmpegSubtitlesConvertor",
                    "format": "srt",
                })

        if self.options.get("metadata", True) and HAS_FFMPEG:
            ydl_opts["postprocessors"].append({"key": "FFmpegMetadata"})
        if self.options.get("embed_thumb", False) and HAS_FFMPEG:
            if self._can_embed_thumbnail(ext):
                ydl_opts["postprocessors"].append({
                    "key": "FFmpegThumbnailsConvertor",
                    "format": "jpg",
                })
                ydl_opts["postprocessors"].append({"key": "EmbedThumbnail"})

        try:
            info, fp = self._download_with_opts(ydl_opts)
            self.finished.emit(self.dl_id, fp)
        except Exception as e:
            if "Cancelled" in str(e):
                self.error.emit(self.dl_id, "Cancelled")
            elif self.options.get("subtitles", False) and self._is_subtitle_error(e):
                try:
                    retry_opts = self._retry_subtitles_without_failed_lang(ydl_opts, e)
                    info, fp = self._download_with_opts(retry_opts)
                    self.finished.emit(self.dl_id, fp)
                except Exception as retry_e:
                    try:
                        retry_opts = self._without_subtitles(ydl_opts)
                        info, fp = self._download_with_opts(retry_opts)
                        self.finished.emit(self.dl_id, fp)
                    except Exception as final_e:
                        self.error.emit(self.dl_id, str(final_e)[:120])
            else:
                self.error.emit(self.dl_id, str(e)[:120])

    def _download_with_opts(self, ydl_opts: dict):
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(self.url, download=True)
            return info, ydl.prepare_filename(info)

    def _is_subtitle_error(self, err: Exception) -> bool:
        msg = str(err).lower()
        return "subtitle" in msg or "subtitles" in msg or "caption" in msg

    def _without_subtitles(self, ydl_opts: dict) -> dict:
        opts = dict(ydl_opts)
        opts.pop("writesubtitles", None)
        opts.pop("writeautomaticsub", None)
        opts.pop("subtitleslangs", None)
        opts.pop("subtitlesformat", None)
        opts["postprocessors"] = [
            pp for pp in opts.get("postprocessors", [])
            if pp.get("key") != "FFmpegSubtitlesConvertor"
        ]
        return opts

    def _retry_subtitles_without_failed_lang(self, ydl_opts: dict, err: Exception) -> dict:
        opts = dict(ydl_opts)
        langs = list(opts.get("subtitleslangs", []))
        msg = str(err)
        failed_lang = None
        match = re.search(r"subtitles for '([^']+)'", msg, re.IGNORECASE)
        if match:
            failed_lang = match.group(1)

        if not failed_lang or failed_lang not in langs or len(langs) <= 1:
            return self._without_subtitles(ydl_opts)

        opts["subtitleslangs"] = [lang for lang in langs if lang != failed_lang]
        return opts

    def _can_embed_thumbnail(self, ext: str) -> bool:
        return ext.lower() in {"mp4", "mkv", "webm", "m4a", "mp3", "opus", "ogg"}


# ── Fetch-info worker (separate, no download) ─────────────────────────────────
class FetchInfoWorker(QThread):
    info_ready = pyqtSignal(dict)
    error      = pyqtSignal(str)

    def __init__(self, url: str, parent=None):
        super().__init__(parent)
        self.url = url

    def run(self):
        if not HAS_YTDLP:
            self.error.emit("yt-dlp not installed")
            return
        try:
            with yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True}) as ydl:
                info = ydl.extract_info(self.url, download=False)
                formats = info.get("formats") or []
                heights = [f.get("height") for f in formats if f.get("height")]
                best_height = max(heights) if heights else info.get("height")
                subtitles = info.get("subtitles") or {}
                auto_subs = info.get("automatic_captions") or {}
                self.info_ready.emit({
                    "title":    info.get("title", "Unknown"),
                    "uploader": info.get("uploader", "Unknown"),
                    "duration": info.get("duration", 0),
                    "thumbnail":info.get("thumbnail", ""),
                    "platform": info.get("extractor_key") or info.get("extractor") or "Web",
                    "view_count": info.get("view_count"),
                    "upload_date": info.get("upload_date", ""),
                    "availability": info.get("availability", "public"),
                    "channel": info.get("channel") or info.get("uploader", "Unknown"),
                    "best_height": best_height,
                    "ext": info.get("ext", "mp4"),
                    "subtitles": sorted(subtitles.keys()),
                    "auto_subtitles": sorted(auto_subs.keys()),
                    "url":      self.url,
                })
        except Exception as e:
            self.error.emit(str(e)[:120])


# ── Thumbnail fetch worker ───────────────────────────────────────────────────
class ThumbnailFetchWorker(QThread):
    data_ready = pyqtSignal(str, bytes)
    error      = pyqtSignal(str, str)

    def __init__(self, url: str, parent=None):
        super().__init__(parent)
        self.url = url

    def run(self):
        if not self.url:
            self.error.emit(self.url, "No thumbnail URL")
            return

        headers = {"User-Agent": "Mozilla/5.0 NovaDL/1.0"}
        try:
            if HAS_REQUESTS:
                r = requests.get(self.url, headers=headers, timeout=12)
                r.raise_for_status()
                data = r.content
            else:
                req = Request(self.url, headers=headers)
                with urlopen(req, timeout=12) as resp:
                    data = resp.read()

            if not data:
                raise ValueError("Empty thumbnail response")
            self.data_ready.emit(self.url, data)
        except Exception as e:
            self.error.emit(self.url, str(e)[:120])


# ══════════════════════════════════════════════════════════════════════════════
#  VIDEO THUMBNAIL PANEL
# ══════════════════════════════════════════════════════════════════════════════
class ThumbnailPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._pixmap: Optional[QPixmap] = None
        self._loading = False
        self.setMinimumSize(280, 158)
        self.setMaximumHeight(180)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def setPixmap(self, px: QPixmap):
        self._pixmap = px
        self._loading = False
        self.update()

    def setLoading(self, loading: bool):
        self._loading = loading
        if loading:
            self._pixmap = None
        self.update()

    def clear(self):
        self._pixmap = None
        self._loading = False
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect())

        # Clip
        path = QPainterPath()
        path.addRoundedRect(r, Theme.R_MD, Theme.R_MD)
        p.setClipPath(path)

        if self._pixmap and not self._pixmap.isNull():
            scaled = self._pixmap.scaled(self.size(),
                                          Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                                          Qt.TransformationMode.SmoothTransformation)
            x = (self.width()  - scaled.width())  // 2
            y = (self.height() - scaled.height()) // 2
            p.drawPixmap(x, y, scaled)
        else:
            # Fallback space scene
            g = QLinearGradient(r.topLeft(), r.bottomRight())
            g.setColorAt(0.0, QColor("#0d1628"))
            g.setColorAt(1.0, QColor("#1a1a3e"))
            p.fillRect(r, g)

            # Stars
            import random
            rng = random.Random(42)
            p.setPen(Qt.PenStyle.NoPen)
            for _ in range(40):
                sx = rng.uniform(0, r.width())
                sy = rng.uniform(0, r.height())
                sz = rng.uniform(0.5, 2.0)
                alpha = rng.randint(120, 255)
                p.setBrush(QColor(255, 255, 255, alpha))
                p.drawEllipse(QRectF(sx - sz/2, sy - sz/2, sz, sz))

            # Planet
            cx, cy, cr = r.width() * 0.75, r.height() * 0.65, 28.0
            pg = QRadialGradient(cx - cr*0.3, cy - cr*0.3, cr * 1.5)
            pg.setColorAt(0.0, QColor("#4a9eff"))
            pg.setColorAt(0.6, QColor("#1a3a7e"))
            pg.setColorAt(1.0, QColor("#0a1a3e"))
            p.setBrush(pg)
            p.drawEllipse(QRectF(cx - cr, cy - cr, cr*2, cr*2))

            # Galaxy glow
            gg = QRadialGradient(r.width() * 0.25, r.height() * 0.3, 50)
            gg.setColorAt(0.0, QColor(255, 200, 60, 60))
            gg.setColorAt(0.4, QColor(0, 212, 255, 30))
            gg.setColorAt(1.0, QColor(0, 0, 0, 0))
            p.setBrush(gg)
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QRectF(r.width()*0.0, r.height()*0.0,
                                  r.width()*0.5, r.height()*0.6))

            if self._loading:
                p.setPen(QPen(QColor(255, 255, 255, 180), 1))
                p.setFont(QFont(Theme.FONT_MONO, 8, QFont.Weight.Bold))
                p.drawText(r, Qt.AlignmentFlag.AlignCenter, "LOADING PREVIEW")

        # Bottom gradient overlay
        ovr = QLinearGradient(0, r.height() * 0.5, 0, r.height())
        ovr.setColorAt(0.0, QColor(0, 0, 0, 0))
        ovr.setColorAt(1.0, QColor(0, 0, 0, 160))
        p.fillRect(r, ovr)

        # Play button
        cx, cy = r.width() / 2, r.height() / 2
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 212, 255, 50))
        p.drawEllipse(QRectF(cx - 22, cy - 22, 44, 44))
        p.setPen(QPen(QColor(0, 212, 255, 180), 1.5))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QRectF(cx - 22, cy - 22, 44, 44))
        # Triangle
        pts = [
            QPoint(int(cx) - 7,  int(cy) - 10),
            QPoint(int(cx) + 13, int(cy)),
            QPoint(int(cx) - 7,  int(cy) + 10),
        ]
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 212, 255, 200))
        p.drawPolygon(QPolygonF([p2f(pt) for pt in pts]))

        p.end()


def p2f(pt: QPoint):
    from PyQt6.QtCore import QPointF
    return QPointF(pt.x(), pt.y())


# ══════════════════════════════════════════════════════════════════════════════
#  TITLE BAR  (custom window chrome)
# ══════════════════════════════════════════════════════════════════════════════
class TitleBar(QWidget):
    def __init__(self, parent: QMainWindow):
        super().__init__(parent)
        self._win  = parent
        self._drag = None
        self.setFixedHeight(38)
        self._build()

    def _build(self):
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 0, 12, 0)
        lay.setSpacing(0)

        # Traffic lights
        for col, tip, fn in [
            ("#ff5f57", "Close",    self._win.close),
            ("#ffbd2e", "Minimize", self._win.showMinimized),
            ("#28c941", "Maximize", self._toggle_max),
        ]:
            btn = QPushButton()
            btn.setFixedSize(12, 12)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setToolTip(tip)
            btn.clicked.connect(fn)
            btn.setStyleSheet(f"""
                QPushButton {{
                    background: {col}; border-radius: 6px; border: none;
                }}
                QPushButton:hover {{
                    background: white;
                }}
            """)
            lay.addWidget(btn)
            lay.addSpacing(6)

        lay.addSpacing(10)

        logo = make_label("Nova", 12, True, Theme.TEXT_1)
        logo2 = make_label("DL", 12, True, Theme.CYAN)
        lay.addWidget(logo)
        lay.addWidget(logo2)
        lay.addSpacing(12)
        lay.addWidget(make_label("v3.0.0 — Ultra Edition", 9,
                                  color=Theme.TEXT_3))
        lay.addStretch()

        if not HAS_YTDLP:
            warn = make_label("⚠ yt-dlp not installed", 9, color=Theme.YELLOW)
            lay.addWidget(warn)
            lay.addSpacing(10)

    def _toggle_max(self):
        if self._win.isMaximized():
            self._win.showNormal()
        else:
            self._win.showMaximized()

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._drag = e.globalPosition().toPoint() - self._win.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if self._drag and e.buttons() == Qt.MouseButton.LeftButton:
            self._win.move(e.globalPosition().toPoint() - self._drag)

    def mouseReleaseEvent(self, e):
        self._drag = None

    def paintEvent(self, event):
        p = QPainter(self)
        r = QRectF(self.rect())
        p.fillRect(r, QColor(255, 255, 255, 6))
        p.setPen(QPen(Theme.BORDER, 1))
        p.drawLine(0, self.height() - 1, self.width(), self.height() - 1)
        p.end()


# ══════════════════════════════════════════════════════════════════════════════
#  MENU BAR
# ══════════════════════════════════════════════════════════════════════════════
class AppMenuBar(QWidget):
    action_requested = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(34)
        self._buttons = {}
        self._active = "File"
        self._build()

    def _build(self):
        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 0, 12, 0)
        lay.setSpacing(4)

        items = {
            "File": ["New URL", "Paste URL", "Open Download Folder", "Exit"],
            "Downloads": ["Start Queue", "Pause All", "Clear Completed"],
            "View": ["Compact Sidebar", "Show Speed Graph", "Reset Layout"],
            "Settings": ["Download Options", "Theme", "Network"],
            "Help": ["Keyboard Shortcuts", "About NovaDL"],
        }
        for name, actions in items.items():
            btn = QPushButton(name)
            btn.setFlat(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setMinimumHeight(24)
            f = QFont(Theme.FONT_SANS, 9)
            f.setWeight(QFont.Weight.Medium)
            btn.setFont(f)
            btn.clicked.connect(lambda checked=False, n=name, a=actions: self._show_menu(n, a))
            self._buttons[name] = btn
            lay.addWidget(btn)

        lay.addStretch()
        self._refresh_buttons()

    def _refresh_buttons(self):
        for name, btn in self._buttons.items():
            active = name == self._active
            btn.setStyleSheet(f"""
                QPushButton {{
                    color: {'rgb(0,212,255)' if active else 'rgba(240,244,255,155)'};
                    background: {'rgba(0,212,255,24)' if active else 'transparent'};
                    border: {'1px solid rgba(0,212,255,55)' if active else '1px solid transparent'};
                    border-radius: 5px;
                    padding: 4px 11px;
                }}
                QPushButton:hover {{
                    background: rgba(255,255,255,16);
                    border: 1px solid rgba(255,255,255,28);
                    color: rgb(240,244,255);
                }}
                QPushButton:pressed {{
                    background: rgba(0,212,255,34);
                    color: rgb(0,212,255);
                }}
            """)

    def _show_menu(self, name: str, actions: list[str]):
        self._active = name
        self._refresh_buttons()

        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu {
                background: rgb(15, 17, 33);
                color: rgba(240,244,255,220);
                border: 1px solid rgba(0,212,255,55);
                border-radius: 7px;
                padding: 6px;
            }
            QMenu::item {
                padding: 6px 24px 6px 12px;
                border-radius: 4px;
                background: transparent;
            }
            QMenu::item:selected {
                background: rgba(0,212,255,28);
                color: rgb(0,212,255);
            }
            QMenu::separator {
                height: 1px;
                background: rgba(255,255,255,18);
                margin: 5px 4px;
            }
        """)

        for i, label in enumerate(actions):
            if i and label in {"Exit", "Reset Layout", "About NovaDL"}:
                menu.addSeparator()
            action = QAction(label, menu)
            action.triggered.connect(lambda checked=False, text=label: self.action_requested.emit(text))
            menu.addAction(action)

        btn = self._buttons[name]
        menu.exec(btn.mapToGlobal(QPoint(0, btn.height() + 2)))

    def paintEvent(self, event):
        p = QPainter(self)
        p.fillRect(QRectF(self.rect()), QColor(255, 255, 255, 4))
        p.setPen(QPen(Theme.BORDER, 1))
        p.drawLine(0, self.height() - 1, self.width(), self.height() - 1)
        p.end()


# ══════════════════════════════════════════════════════════════════════════════
#  URL BAR
# ══════════════════════════════════════════════════════════════════════════════
class UrlBar(QWidget):
    fetch_requested = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(46)
        self._build()

    def _build(self):
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 6, 14, 6)
        lay.setSpacing(8)

        lbl = make_label("URL", 9, True, Theme.CYAN, mono=True)
        lbl.setStyleSheet("color: rgb(0,212,255); letter-spacing: 2px; background: transparent;")
        lay.addWidget(lbl)

        self.url_edit = DarkLineEdit(
            "Paste video URL here (YouTube, Vimeo, TikTok, Facebook…)", mono=True)
        self.url_edit.setMinimumHeight(30)
        self.url_edit.setMinimumWidth(180)
        self.url_edit.returnPressed.connect(self._on_fetch)
        lay.addWidget(self.url_edit)

        paste_btn = GhostButton("📋 Paste")
        paste_btn.setMinimumWidth(108)
        paste_btn.clicked.connect(self._on_paste)
        lay.addWidget(paste_btn)

        fetch_btn = AccentButton("⚡ Fetch", small=True)
        fetch_btn.setMinimumWidth(88)
        fetch_btn.clicked.connect(self._on_fetch)
        lay.addWidget(fetch_btn)

    def _on_paste(self):
        cb = QApplication.clipboard()
        self.url_edit.setText(cb.text())

    def _on_fetch(self):
        url = self.url_edit.text().strip()
        if url:
            self.fetch_requested.emit(url)

    def paintEvent(self, event):
        p = QPainter(self)
        p.fillRect(QRectF(self.rect()), QColor(255, 255, 255, 5))
        p.setPen(QPen(Theme.BORDER, 1))
        p.drawLine(0, self.height() - 1, self.width(), self.height() - 1)
        p.end()


# ══════════════════════════════════════════════════════════════════════════════
#  SETTINGS DIALOG
# ══════════════════════════════════════════════════════════════════════════════
class SettingsDialog(QDialog):
    def __init__(self, settings: dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Settings")
        self.setModal(True)
        self.setMinimumWidth(460)
        self._settings = settings
        self._build()
        self._load(settings)

    def _build(self):
        self.setStyleSheet("""
            QDialog {
                background: rgb(13, 15, 30);
                color: rgb(240,244,255);
            }
            QLabel {
                background: transparent;
            }
        """)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(12)

        hdr = QHBoxLayout()
        dot = QLabel()
        dot.setFixedSize(7, 7)
        dot.setStyleSheet("background: rgb(0,212,255); border-radius: 3px;")
        hdr.addWidget(dot)
        hdr.addWidget(make_label("DOWNLOAD OPTIONS", 9, True, Theme.TEXT_3))
        hdr.addStretch()
        lay.addLayout(hdr)

        path_lbl = make_label("DEFAULT SAVE LOCATION", 8, True, Theme.TEXT_3)
        lay.addWidget(path_lbl)
        path_row = QHBoxLayout()
        path_row.setSpacing(8)
        self.path_edit = DarkLineEdit(str(Path.home() / "Downloads"), mono=True)
        path_row.addWidget(self.path_edit)
        browse = GhostButton("Browse")
        browse.setMinimumWidth(86)
        browse.clicked.connect(self._browse)
        path_row.addWidget(browse)
        lay.addLayout(path_row)

        qf = QHBoxLayout()
        qf.setSpacing(10)
        qf.addLayout(self._combo_block("QUALITY", "quality_cb", [
            "4K (2160p)", "1440p (2K)", "1080p (Full HD)",
            "720p (HD)", "480p (SD)", "360p", "Audio Only"
        ]))
        qf.addLayout(self._combo_block("FORMAT", "format_cb", [
            "MP4", "MKV", "WEBM", "AVI", "MP3", "AAC", "FLAC", "WAV", "OPUS"
        ]))
        lay.addLayout(qf)

        self.cb_meta = self._make_checkbox("Add Metadata to File")
        self.cb_meta_file = self._make_checkbox("Save Metadata JSON + Description")
        self.cb_thumb = self._make_checkbox("Embed Thumbnail / Save Cover Art")
        self.cb_subs = self._make_checkbox("Download Subtitles + Auto Captions")
        for cb in [self.cb_meta, self.cb_meta_file, self.cb_thumb, self.cb_subs]:
            lay.addWidget(cb)

        sub_row = QHBoxLayout()
        sub_row.setSpacing(10)
        sub_row.addLayout(self._combo_block("SUBTITLE FORMAT", "subtitle_format_cb", ["SRT", "VTT"]))
        sub_row.addLayout(self._combo_block("SUBTITLE LANGUAGE", "subtitle_lang_cb", ["English", "Khmer", "All Available"]))
        lay.addLayout(sub_row)

        max_row = QHBoxLayout()
        max_row.setSpacing(8)
        max_row.addWidget(make_label("MAX PARALLEL DOWNLOADS", 8, True, Theme.TEXT_3))
        self.max_dl_spin = QSpinBox()
        self.max_dl_spin.setRange(1, 5)
        self.max_dl_spin.setValue(3)
        self.max_dl_spin.setFixedWidth(58)
        self.max_dl_spin.setStyleSheet("""
            QSpinBox {
                background: rgba(255,255,255,14);
                border: 1px solid rgba(255,255,255,20);
                border-radius: 8px;
                color: rgb(240,244,255);
                padding: 4px 6px;
                font-family: Consolas; font-size: 10pt;
            }
        """)
        max_row.addWidget(self.max_dl_spin)
        max_row.addStretch()
        lay.addLayout(max_row)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        cancel = GhostButton("Cancel")
        cancel.clicked.connect(self.reject)
        save = AccentButton("Save Settings", small=True)
        save.clicked.connect(self.accept)
        btn_row.addWidget(cancel)
        btn_row.addWidget(save)
        lay.addLayout(btn_row)

    def _combo_block(self, label: str, attr: str, items: list[str]):
        block = QVBoxLayout()
        block.setSpacing(4)
        block.addWidget(make_label(label, 8, True, Theme.TEXT_3))
        cb = QComboBox()
        cb.setStyleSheet(COMBO_SS)
        cb.setMinimumHeight(32)
        cb.addItems(items)
        setattr(self, attr, cb)
        block.addWidget(cb)
        return block

    def _make_checkbox(self, text: str) -> QCheckBox:
        cb = QCheckBox(text)
        cb.setStyleSheet("""
            QCheckBox {
                color: rgba(240,244,255,160);
                font-size: 10pt;
                spacing: 8px;
            }
            QCheckBox::indicator {
                width: 15px; height: 15px;
                border-radius: 4px;
                border: 1px solid rgba(0,212,255,80);
                background: rgba(0,212,255,15);
            }
            QCheckBox::indicator:checked {
                background: rgba(0,212,255,50);
                border: 1px solid rgba(0,212,255,180);
            }
        """)
        return cb

    def _load(self, settings: dict):
        self.path_edit.setText(settings.get("save_dir", str(Path.home() / "Downloads")))
        self._set_combo(self.quality_cb, settings.get("quality", "1080p (Full HD)"))
        self._set_combo(self.format_cb, settings.get("format", "MP4"))
        self.cb_meta.setChecked(settings.get("metadata", True))
        self.cb_meta_file.setChecked(settings.get("metadata_file", False))
        self.cb_thumb.setChecked(settings.get("embed_thumb", True))
        self.cb_subs.setChecked(settings.get("subtitles", False))
        self._set_combo(self.subtitle_format_cb, settings.get("subtitle_format", "SRT"))
        self._set_combo(self.subtitle_lang_cb, settings.get("subtitle_lang", "English"))
        self.max_dl_spin.setValue(int(settings.get("max_parallel", 3)))

    def _set_combo(self, combo: QComboBox, value: str):
        idx = combo.findText(value)
        if idx >= 0:
            combo.setCurrentIndex(idx)

    def _browse(self):
        path = QFileDialog.getExistingDirectory(
            self, "Select Default Download Folder",
            self.path_edit.text() or str(Path.home()))
        if path:
            self.path_edit.setText(path)

    def settings(self) -> dict:
        return {
            "save_dir": self.path_edit.text().strip() or str(Path.home() / "Downloads"),
            "quality": self.quality_cb.currentText(),
            "format": self.format_cb.currentText(),
            "metadata": self.cb_meta.isChecked(),
            "metadata_file": self.cb_meta_file.isChecked(),
            "embed_thumb": self.cb_thumb.isChecked(),
            "subtitles": self.cb_subs.isChecked(),
            "subtitle_format": self.subtitle_format_cb.currentText(),
            "subtitle_lang": self.subtitle_lang_cb.currentText(),
            "max_parallel": self.max_dl_spin.value(),
        }


# ══════════════════════════════════════════════════════════════════════════════
#  LEFT PANEL
# ══════════════════════════════════════════════════════════════════════════════
class LeftPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedWidth(320)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        self._build()

    def _build(self):
        root_lay = QVBoxLayout(self)
        root_lay.setContentsMargins(0, 0, 0, 0)
        root_lay.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet("""
            QScrollArea, QScrollArea > QWidget, QScrollArea > QWidget > QWidget {
                background: transparent;
                border: none;
            }
            QScrollBar:vertical {
                background: transparent;
                width: 5px;
                margin: 4px 0 4px 0;
            }
            QScrollBar::handle:vertical {
                background: rgba(255,255,255,35);
                border-radius: 2px;
            }
            QScrollBar::add-line:vertical,
            QScrollBar::sub-line:vertical {
                height: 0;
            }
        """)

        body = QWidget()
        scroll.setWidget(body)
        root_lay.addWidget(scroll)

        lay = QVBoxLayout(body)
        lay.setContentsMargins(12, 12, 12, 18)
        lay.setSpacing(9)

        # Thumbnail
        self.thumb = ThumbnailPanel()
        lay.addWidget(self.thumb)

        # Info strip
        strip = QFrame()
        self._info_strip = strip
        strip.setStyleSheet("""
            QFrame {
                background: rgba(255,255,255,8);
                border: 1px solid rgba(255,255,255,18);
                border-radius: 7px;
            }
        """)
        strip_lay = QHBoxLayout(strip)
        strip_lay.setContentsMargins(8, 4, 8, 4)
        strip_lay.setSpacing(4)
        self._fmt_lbl = make_label("MP4 · H.264", 8, True, Theme.TEXT_3, mono=True)
        self._dur_lbl = make_label("—:——", 8, True, Theme.TEXT_3, mono=True)
        self._sub_lbl = make_label("EN / KH", 8, True, Theme.TEXT_3, mono=True)
        for lbl in [self._fmt_lbl, self._dur_lbl, self._sub_lbl]:
            lbl.setMinimumWidth(0)
            lbl.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        strip_lay.addWidget(make_label("🎞", 9))
        strip_lay.addWidget(self._fmt_lbl)
        strip_lay.addStretch()
        strip_lay.addWidget(make_label("⏱", 9))
        strip_lay.addWidget(self._dur_lbl)
        strip_lay.addStretch()
        strip_lay.addWidget(make_label("🌐", 9))
        strip_lay.addWidget(self._sub_lbl)
        lay.addWidget(strip)

        # Video details card
        det_card = GlassCard(radius=Theme.R_MD)
        det_lay = QVBoxLayout(det_card)
        det_lay.setContentsMargins(12, 10, 12, 12)
        det_lay.setSpacing(8)

        # Card header
        hdr = QHBoxLayout()
        dot = QLabel()
        dot.setFixedSize(6, 6)
        dot.setStyleSheet("background: rgb(0,212,255); border-radius: 3px;")
        hdr.addWidget(dot)
        hdr.addWidget(make_label("VIDEO DETAILS", 8, True, Theme.TEXT_3))
        hdr.addStretch()
        det_lay.addLayout(hdr)

        self._title_lbl = make_label("Paste a URL to begin…", 12, True)
        self._title_lbl.setWordWrap(True)
        det_lay.addWidget(self._title_lbl)

        self._author_lbl = make_label("—", 10, True, Theme.CYAN)
        det_lay.addWidget(self._author_lbl)

        # Grid of detail fields
        grid = QGridLayout()
        grid.setSpacing(6)
        fields = [
            ("Duration", "—"),
            ("Quality",  "—"),
            ("Platform", "—"),
            ("Views",    "—"),
            ("Uploaded", "—"),
            ("Status",   "—"),
            ("Channel",  "—"),
            ("Subtitles","—"),
        ]
        self._field_vals = {}
        for i, (lbl, val) in enumerate(fields):
            row, col = i, 0
            cell = QFrame()
            cell.setMinimumHeight(42)
            cell.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
            cell.setStyleSheet("""
                QFrame {
                    background: rgba(255,255,255,6);
                    border: 1px solid rgba(255,255,255,15);
                    border-radius: 7px;
                }
            """)
            cl = QVBoxLayout(cell)
            cl.setContentsMargins(8, 5, 8, 5)
            cl.setSpacing(1)
            cl.addWidget(make_label(lbl.upper(), 7, True, Theme.TEXT_3))
            v = make_label(val, 10, True, Theme.TEXT_1, mono=True)
            v.setWordWrap(False)
            cl.addWidget(v)
            self._field_vals[lbl] = v
            grid.addWidget(cell, row, col)
        grid.setColumnStretch(0, 1)
        det_lay.addLayout(grid)
        lay.addWidget(det_card)

        # Session stats
        stats_card = GlassCard(radius=Theme.R_MD)
        st_lay = QVBoxLayout(stats_card)
        st_lay.setContentsMargins(12, 10, 12, 10)
        st_lay.setSpacing(6)
        hdr2 = QHBoxLayout()
        dot2 = QLabel(); dot2.setFixedSize(6,6)
        dot2.setStyleSheet("background: rgb(0,255,136); border-radius: 3px;")
        hdr2.addWidget(dot2)
        hdr2.addWidget(make_label("SESSION STATS", 8, True, Theme.TEXT_3))
        hdr2.addStretch()
        st_lay.addLayout(hdr2)
        mini = QHBoxLayout(); mini.setSpacing(6)
        for val_text, lbl_text, color in [
            ("0",   "Active",  Theme.GREEN),
            ("0.0", "MB/s",   Theme.CYAN),
            ("0",   "Queued", Theme.YELLOW),
        ]:
            mc = QFrame()
            mc.setStyleSheet("""
                QFrame {
                    background: rgba(255,255,255,6);
                    border: 1px solid rgba(255,255,255,15);
                    border-radius: 7px;
                }
            """)
            ml = QVBoxLayout(mc)
            ml.setContentsMargins(6, 4, 6, 4)
            ml.setAlignment(Qt.AlignmentFlag.AlignCenter)
            v_lbl = make_label(val_text, 15, True, color, mono=True)
            v_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            ml.addWidget(v_lbl)
            ml.addWidget(make_label(lbl_text, 7, True, Theme.TEXT_3))
            if lbl_text == "Active":
                self._stat_active = v_lbl
            elif lbl_text == "MB/s":
                self._stat_speed  = v_lbl
            else:
                self._stat_queued = v_lbl
            mini.addWidget(mc)
        st_lay.addLayout(mini)
        lay.addWidget(stats_card)

        # Speed chart card
        chart_card = GlassCard(radius=Theme.R_MD)
        ch_lay = QVBoxLayout(chart_card)
        ch_lay.setContentsMargins(12, 10, 12, 10)
        ch_lay.setSpacing(4)
        hdr3 = QHBoxLayout()
        dot3 = QLabel(); dot3.setFixedSize(6,6)
        dot3.setStyleSheet("background: rgb(0,212,255); border-radius: 3px;")
        hdr3.addWidget(dot3)
        hdr3.addWidget(make_label("SPEED GRAPH", 8, True, Theme.TEXT_3))
        hdr3.addStretch()
        self._chart_speed_lbl = make_label("0 MB/s", 10, True, Theme.CYAN, mono=True)
        hdr3.addWidget(self._chart_speed_lbl)
        ch_lay.addLayout(hdr3)
        self.chart = SpeedChart()
        ch_lay.addWidget(self.chart)
        self._chart_card = chart_card
        lay.addWidget(chart_card)

        lay.addStretch()

    # ── public API ──────────────────────────────────────────────────────────
    def set_video_info(self, info: dict):
        self._title_lbl.setText(info.get("title", "Unknown"))
        self._author_lbl.setText("✦ " + info.get("uploader", "Unknown"))

        dur = info.get("duration", 0)
        duration_text = "—"
        if dur:
            m, s = divmod(int(dur), 60)
            h, m = divmod(m, 60)
            duration_text = f"{h:02d}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"

        height = info.get("best_height")
        ext = (info.get("ext") or "mp4").upper()
        quality = f"{height}p · {ext}" if height else ext

        subs = info.get("subtitles") or []
        auto_subs = info.get("auto_subtitles") or []
        sub_count = len(set(subs + auto_subs))
        sub_text = f"{sub_count} tracks" if sub_count else "None"

        self._fmt_lbl.setText(quality)
        self._dur_lbl.setText(duration_text)
        self._sub_lbl.setText(sub_text)

        values = {
            "Duration": duration_text,
            "Quality": quality,
            "Platform": info.get("platform", "Web"),
            "Views": self._format_count(info.get("view_count")),
            "Uploaded": self._format_date(info.get("upload_date", "")),
            "Status": str(info.get("availability") or "public").replace("_", " ").title(),
            "Channel": self._short_text(info.get("channel") or info.get("uploader") or "Unknown", 22),
            "Subtitles": sub_text,
        }
        for key, value in values.items():
            self._field_vals[key].setText(value)

    def _format_count(self, value):
        if value is None:
            return "—"
        try:
            n = int(value)
        except (TypeError, ValueError):
            return "—"
        if n >= 1_000_000_000:
            return f"{n / 1_000_000_000:.1f}B"
        if n >= 1_000_000:
            return f"{n / 1_000_000:.1f}M"
        if n >= 1_000:
            return f"{n / 1_000:.1f}K"
        return str(n)

    def _format_date(self, value: str):
        if not value:
            return "—"
        try:
            return datetime.strptime(value, "%Y%m%d").strftime("%Y-%m-%d")
        except ValueError:
            return value

    def _short_text(self, value: str, max_len: int):
        value = str(value)
        return value if len(value) <= max_len else value[:max_len - 1] + "…"

    def clear_video_info(self):
        self.thumb.clear()
        self._title_lbl.setText("Paste a URL to begin...")
        self._author_lbl.setText("-")
        self._fmt_lbl.setText("MP4 · H.264")
        self._dur_lbl.setText("--:--")
        self._sub_lbl.setText("EN / KH")
        for key, value in {
            "Duration": "-",
            "Quality": "-",
            "Platform": "-",
            "Views": "-",
            "Uploaded": "-",
            "Status": "-",
            "Channel": "-",
            "Subtitles": "-",
        }.items():
            self._field_vals[key].setText(value)

    def set_compact(self, compact: bool):
        self.setFixedWidth(230 if compact else 320)
        self.thumb.setVisible(not compact)
        self._info_strip.setVisible(not compact)

    def set_speed_graph_visible(self, visible: bool):
        self._chart_card.setVisible(visible)

    def update_stats(self, active: int, speed: float, queued: int = 0):
        self._stat_active.setText(str(active))
        self._stat_speed.setText(f"{speed:.1f}")
        self._stat_queued.setText(str(queued))
        self._chart_speed_lbl.setText(f"{speed:.1f} MB/s")
        self.chart.push(speed)

    def paintEvent(self, event):
        p = QPainter(self)
        r = QRectF(self.rect())
        p.fillRect(r, QColor(0, 0, 0, 0))
        p.setPen(QPen(Theme.BORDER, 1))
        p.drawLine(int(r.right()), 0, int(r.right()), int(r.height()))
        p.end()


# ══════════════════════════════════════════════════════════════════════════════
#  RIGHT PANEL
# ══════════════════════════════════════════════════════════════════════════════
class RightPanel(QWidget):
    download_requested = pyqtSignal(dict)
    history_clear_requested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        self._build()

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(8, 12, 12, 12)
        root.setSpacing(10)

        # ── Download Config Card ────────────────────────────────────────────
        cfg = GlassCard(radius=Theme.R_MD)
        cl = QVBoxLayout(cfg)
        cl.setContentsMargins(14, 10, 14, 14)
        cl.setSpacing(10)

        # Header
        ch = QHBoxLayout()
        dot = QLabel(); dot.setFixedSize(6,6)
        dot.setStyleSheet("background: rgb(0,212,255); border-radius: 3px;")
        ch.addWidget(dot)
        ch.addWidget(make_label("DOWNLOAD CONFIGURATION", 8, True, Theme.TEXT_3))
        ch.addStretch()
        self._cfg_title = make_label("—", 9, color=Theme.TEXT_3)
        self._cfg_title.setMinimumWidth(0)
        self._cfg_title.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        ch.addWidget(self._cfg_title)
        cl.addLayout(ch)

        # Quality + Format row
        qf = QHBoxLayout(); qf.setSpacing(10)

        ql = QVBoxLayout(); ql.setSpacing(4)
        ql.addWidget(make_label("QUALITY", 8, True, Theme.TEXT_3))
        self.quality_cb = QComboBox()
        self.quality_cb.setStyleSheet(COMBO_SS)
        self.quality_cb.setMinimumHeight(32)
        self.quality_cb.addItems([
            "4K (2160p)", "1440p (2K)", "1080p (Full HD)",
            "720p (HD)", "480p (SD)", "360p", "Audio Only"
        ])
        self.quality_cb.setCurrentIndex(2)
        self.quality_cb.currentTextChanged.connect(lambda _: self._sync_quality_chip())
        ql.addWidget(self.quality_cb)
        qf.addLayout(ql)

        fl = QVBoxLayout(); fl.setSpacing(4)
        fl.addWidget(make_label("FORMAT", 8, True, Theme.TEXT_3))
        self.format_cb = QComboBox()
        self.format_cb.setStyleSheet(COMBO_SS)
        self.format_cb.setMinimumHeight(32)
        self.format_cb.addItems(["MP4", "MKV", "WEBM", "AVI",
                                  "───────",
                                  "MP3", "AAC", "FLAC", "WAV", "OPUS"])
        self._last_valid_format = "MP4"
        self.format_cb.currentTextChanged.connect(self._on_format_changed)
        fl.addWidget(self.format_cb)
        qf.addLayout(fl)
        cl.addLayout(qf)

        # Quick resolution chips
        chips_lbl = make_label("QUICK SELECT", 8, True, Theme.TEXT_3)
        cl.addWidget(chips_lbl)
        chips_row = QHBoxLayout(); chips_row.setSpacing(5)
        self._chips = []
        for qual in ["480p", "720p", "1080p", "1440p", "4K", "Audio"]:
            btn = QPushButton(qual)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setFixedHeight(24)
            btn.setCheckable(True)
            btn.setChecked(qual == "1080p")
            btn.setStyleSheet("""
                QPushButton {
                    background: rgba(255,255,255,8);
                    border: 1px solid rgba(255,255,255,20);
                    border-radius: 5px;
                    color: rgba(240,244,255,140);
                    font-size: 9pt; padding: 0 8px;
                }
                QPushButton:checked {
                    background: rgba(0,212,255,20);
                    border: 1px solid rgba(0,212,255,70);
                    color: rgb(0,212,255);
                }
                QPushButton:hover { background: rgba(255,255,255,16); }
            """)
            btn.toggled.connect(lambda checked, q=qual, b=btn: self._chip_toggled(q, b, checked))
            chips_row.addWidget(btn)
            self._chips.append((qual, btn))
        chips_row.addStretch()
        cl.addLayout(chips_row)

        # Save path
        path_lbl = make_label("SAVE LOCATION", 8, True, Theme.TEXT_3)
        cl.addWidget(path_lbl)
        path_row = QHBoxLayout(); path_row.setSpacing(6)
        self.path_edit = DarkLineEdit(
            str(Path.home() / "Downloads"), mono=True)
        self.path_edit.setText(str(Path.home() / "Downloads"))
        path_row.addWidget(self.path_edit)
        browse = GhostButton("📁 Browse")
        browse.setMinimumWidth(120)
        browse.clicked.connect(self._browse)
        path_row.addWidget(browse)
        cl.addLayout(path_row)

        # Checkboxes
        self.cb_meta   = self._make_checkbox("Add Metadata to File", True)
        self.cb_meta_file = self._make_checkbox("Save Metadata JSON + Description", False)
        self.cb_thumb  = self._make_checkbox("Embed Thumbnail / Save Cover Art", True)
        self.cb_subs   = self._make_checkbox("Download Subtitles + Auto Captions", False)
        for cb in [self.cb_meta, self.cb_meta_file, self.cb_thumb, self.cb_subs]:
            cl.addWidget(cb)

        sub_row = QHBoxLayout()
        sub_row.setSpacing(10)
        sub_fmt = QVBoxLayout()
        sub_fmt.setSpacing(4)
        sub_fmt.addWidget(make_label("SUBTITLE FORMAT", 8, True, Theme.TEXT_3))
        self.subtitle_format_cb = QComboBox()
        self.subtitle_format_cb.setStyleSheet(COMBO_SS)
        self.subtitle_format_cb.setMinimumHeight(32)
        self.subtitle_format_cb.addItems(["SRT", "VTT"])
        sub_fmt.addWidget(self.subtitle_format_cb)
        sub_row.addLayout(sub_fmt)

        sub_lang = QVBoxLayout()
        sub_lang.setSpacing(4)
        sub_lang.addWidget(make_label("SUBTITLE LANGUAGE", 8, True, Theme.TEXT_3))
        self.subtitle_lang_cb = QComboBox()
        self.subtitle_lang_cb.setStyleSheet(COMBO_SS)
        self.subtitle_lang_cb.setMinimumHeight(32)
        self.subtitle_lang_cb.addItems(["English", "Khmer", "All Available"])
        sub_lang.addWidget(self.subtitle_lang_cb)
        sub_row.addLayout(sub_lang)
        cl.addLayout(sub_row)

        # Concurrent downloads row
        conc_row = QHBoxLayout(); conc_row.setSpacing(8)
        conc_row.addWidget(make_label("MAX PARALLEL DOWNLOADS", 8, True, Theme.TEXT_3))
        self.max_dl_spin = QSpinBox()
        self.max_dl_spin.setRange(1, 5)
        self.max_dl_spin.setValue(3)
        self.max_dl_spin.setFixedWidth(54)
        self.max_dl_spin.setStyleSheet(f"""
            QSpinBox {{
                background: rgba(255,255,255,14);
                border: 1px solid rgba(255,255,255,20);
                border-radius: {Theme.R_SM}px;
                color: rgb(240,244,255);
                padding: 4px 6px;
                font-family: Consolas; font-size: 10pt;
            }}
            QSpinBox::up-button, QSpinBox::down-button {{
                width: 16px;
                border: none;
                background: rgba(255,255,255,10);
            }}
        """)
        conc_row.addWidget(self.max_dl_spin)
        conc_row.addStretch()
        cl.addLayout(conc_row)

        # Download button
        self.dl_btn = AccentButton("⬇  Download Now")
        self.dl_btn.clicked.connect(self._on_download)
        cl.addWidget(self.dl_btn)

        root.addWidget(cfg)

        # ── Queue + History tabs ──────────────────────────────────────────────
        q_card = GlassCard(radius=Theme.R_MD)
        q_card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        ql2 = QVBoxLayout(q_card)
        ql2.setContentsMargins(14, 10, 14, 10)
        ql2.setSpacing(8)

        # Queue header row
        qh = QHBoxLayout(); qh.setSpacing(6)
        dot2 = QLabel(); dot2.setFixedSize(6,6)
        dot2.setStyleSheet("background: rgb(0,212,255); border-radius: 3px;")
        qh.addWidget(dot2)
        qh.addWidget(make_label("DOWNLOADS", 8, True, Theme.TEXT_3))
        self._queue_count = make_label("0 items", 8, color=Theme.CYAN, mono=True)
        qh.addWidget(self._queue_count)
        qh.addStretch()
        # Clear history button
        self._clr_hist_btn = GhostButton("Clear History", color=Theme.TEXT_3)
        self._clr_hist_btn.setMinimumWidth(104)
        self._clr_hist_btn.setFixedHeight(30)
        self._clr_hist_btn.hide()
        self._clr_hist_btn.clicked.connect(self._clear_history)
        qh.addWidget(self._clr_hist_btn)
        ql2.addLayout(qh)

        # Tab strip
        self._tab_bar = QTabWidget()
        self._tab_bar.setStyleSheet("""
            QTabWidget::pane {
                border: none; background: transparent;
            }
            QTabBar::tab {
                background: rgba(255,255,255,8);
                border: 1px solid rgba(255,255,255,18);
                border-radius: 6px;
                color: rgba(240,244,255,130);
                padding: 4px 14px;
                margin-right: 4px;
                font-size: 9pt;
            }
            QTabBar::tab:selected {
                background: rgba(0,212,255,20);
                border: 1px solid rgba(0,212,255,70);
                color: rgb(0,212,255);
            }
            QTabBar::tab:hover {
                background: rgba(255,255,255,16);
                color: rgb(240,244,255);
            }
        """)
        self._tab_bar.currentChanged.connect(self._on_tab_changed)

        # ── Downloads tab ──────────────────────────────────────────────
        dl_tab = QWidget()
        dl_tab.setStyleSheet("background: transparent;")
        dl_tab_lay = QVBoxLayout(dl_tab)
        dl_tab_lay.setContentsMargins(0, 6, 0, 0)
        dl_tab_lay.setSpacing(6)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet("QScrollArea { background: transparent; }")
        self._dl_container = QWidget()
        self._dl_container.setStyleSheet("background: transparent;")
        self._dl_layout = QVBoxLayout(self._dl_container)
        self._dl_layout.setContentsMargins(0, 0, 0, 0)
        self._dl_layout.setSpacing(6)
        self._dl_layout.addStretch()
        scroll.setWidget(self._dl_container)
        dl_tab_lay.addWidget(scroll)

        self._empty_lbl = make_label(
            "No downloads yet.\nPaste a URL above and press Fetch → Download.",
            11, color=Theme.TEXT_3)
        self._empty_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty_lbl.setWordWrap(True)
        dl_tab_lay.addWidget(self._empty_lbl)
        self._tab_bar.addTab(dl_tab, "📥 Downloads")

        # ── History tab ───────────────────────────────────────────────
        hist_tab = QWidget()
        hist_tab.setStyleSheet("background: transparent;")
        hist_tab_lay = QVBoxLayout(hist_tab)
        hist_tab_lay.setContentsMargins(0, 6, 0, 0)
        hist_tab_lay.setSpacing(0)

        self._hist_list = QListWidget()
        self._hist_list.setStyleSheet("""
            QListWidget {
                background: transparent;
                border: none;
                color: rgb(240,244,255);
                font-size: 10pt;
            }
            QListWidget::item {
                padding: 6px 4px;
                border-bottom: 1px solid rgba(255,255,255,12);
            }
            QListWidget::item:selected {
                background: rgba(0,212,255,20);
                border-radius: 6px;
            }
            QListWidget::item:hover {
                background: rgba(255,255,255,8);
                border-radius: 6px;
            }
        """)
        self._hist_list.setWordWrap(True)
        self._hist_empty_lbl = make_label(
            "No download history yet.", 11, color=Theme.TEXT_3)
        self._hist_empty_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hist_tab_lay.addWidget(self._hist_list)
        hist_tab_lay.addWidget(self._hist_empty_lbl)
        self._tab_bar.addTab(hist_tab, "📚 History")

        ql2.addWidget(self._tab_bar)
        root.addWidget(q_card)

        # Store state
        self._current_url: str = ""
        self._current_title: str = ""
        self._cfg_full_title: str = ""
        self._items: dict[str, DownloadItemWidget] = {}
        self._pending_cfgs: list[dict] = []   # auto-queue buffer


    # ── helpers ─────────────────────────────────────────────────────────────
    def _make_checkbox(self, text: str, checked: bool) -> QCheckBox:
        cb = QCheckBox(text)
        cb.setChecked(checked)
        cb.setStyleSheet("""
            QCheckBox {
                color: rgba(240,244,255,140);
                font-size: 10pt;
                spacing: 8px;
            }
            QCheckBox::indicator {
                width: 15px; height: 15px;
                border-radius: 4px;
                border: 1px solid rgba(0,212,255,80);
                background: rgba(0,212,255,15);
            }
            QCheckBox::indicator:checked {
                background: rgba(0,212,255,50);
                border: 1px solid rgba(0,212,255,180);
                image: none;
            }
            QCheckBox::indicator:hover {
                border: 1px solid rgba(0,212,255,150);
            }
        """)
        return cb

    def _chip_toggled(self, qual: str, sender_btn, checked: bool):
        if not checked:
            return
        # Uncheck others
        for q, b in self._chips:
            if b is not sender_btn:
                b.setChecked(False)
        # Map to combobox
        map_ = {"480p": 4, "720p": 3, "1080p": 2, "1440p": 1, "4K": 0, "Audio": 6}
        idx = map_.get(qual, 2)
        self.quality_cb.setCurrentIndex(idx)

    def _sync_quality_chip(self):
        current = self.quality_cb.currentText()
        wanted = "1080p"
        if "2160" in current:
            wanted = "4K"
        elif "1440" in current:
            wanted = "1440p"
        elif "720" in current:
            wanted = "720p"
        elif "480" in current:
            wanted = "480p"
        elif "Audio" in current:
            wanted = "Audio"
        elif "360" in current:
            wanted = ""
        for q, btn in self._chips:
            btn.blockSignals(True)
            btn.setChecked(q == wanted)
            btn.blockSignals(False)

    def _on_format_changed(self, text: str):
        if text.startswith("─"):
            self._set_combo(self.format_cb, self._last_valid_format)
            return
        self._last_valid_format = text
        audio_formats = {"MP3", "AAC", "FLAC", "WAV", "OPUS"}
        if text in audio_formats and self.quality_cb.currentText() != "Audio Only":
            self.quality_cb.setCurrentText("Audio Only")
            self._sync_quality_chip()

    def _browse(self):
        path = QFileDialog.getExistingDirectory(
            self, "Select Download Folder",
            self.path_edit.text() or str(Path.home()))
        if path:
            self.path_edit.setText(path)

    def _on_download(self):
        if not self._current_url:
            QMessageBox.warning(self, "No URL", "Please fetch a video URL first.")
            return
        if self.format_cb.currentText().startswith("─"):
            self.format_cb.setCurrentText(self._last_valid_format)
        self.download_requested.emit({
            "url":      self._current_url,
            "title":    self._current_title,
            "quality":  self.quality_cb.currentText(),
            "format":   self.format_cb.currentText(),
            "save_dir": self.path_edit.text(),
            "options": {
                "metadata":      self.cb_meta.isChecked(),
                "metadata_file": self.cb_meta_file.isChecked(),
                "embed_thumb":   self.cb_thumb.isChecked(),
                "subtitles":     self.cb_subs.isChecked(),
                "subtitle_format": self.subtitle_format_cb.currentText(),
                "subtitle_langs":  self._subtitle_langs(),
            }
        })

    def _subtitle_langs(self) -> list[str]:
        choice = self.subtitle_lang_cb.currentText()
        if choice == "English":
            return ["en"]
        if choice == "Khmer":
            return ["km"]
        if choice == "All Available":
            return ["all"]
        return ["en"]

    def settings(self) -> dict:
        return {
            "save_dir": self.path_edit.text().strip() or str(Path.home() / "Downloads"),
            "quality": self.quality_cb.currentText(),
            "format": self.format_cb.currentText(),
            "metadata": self.cb_meta.isChecked(),
            "metadata_file": self.cb_meta_file.isChecked(),
            "embed_thumb": self.cb_thumb.isChecked(),
            "subtitles": self.cb_subs.isChecked(),
            "subtitle_format": self.subtitle_format_cb.currentText(),
            "subtitle_lang": self.subtitle_lang_cb.currentText(),
            "max_parallel": self.max_dl_spin.value(),
        }

    def _on_tab_changed(self, idx: int):
        # Show clear history button only on history tab
        self._clr_hist_btn.setVisible(idx == 1)

    def _clear_history(self):
        self.history_clear_requested.emit()

    def clear_history_ui(self):
        self._hist_list.clear()
        self._hist_empty_lbl.show()

    def add_history_item(self, entry: dict):
        """Add one completed download record to the History tab."""
        title = entry.get("title", "Unknown")[:60]
        date  = entry.get("date", "")
        qual  = entry.get("quality", "")
        fmt   = entry.get("format", "")
        text  = f"✓  {title}\n   {qual} · {fmt}  —  {date}"
        item  = QListWidgetItem(text)
        item.setFont(QFont(Theme.FONT_SANS, 9))
        item.setForeground(QColor(240, 244, 255, 180))
        self._hist_list.insertItem(0, item)
        self._hist_empty_lbl.hide()


    def apply_settings(self, settings: dict):
        self.path_edit.setText(settings.get("save_dir", self.path_edit.text()))
        self._set_combo(self.quality_cb, settings.get("quality", self.quality_cb.currentText()))
        self._set_combo(self.format_cb, settings.get("format", self.format_cb.currentText()))
        self.cb_meta.setChecked(settings.get("metadata", self.cb_meta.isChecked()))
        self.cb_meta_file.setChecked(settings.get("metadata_file", self.cb_meta_file.isChecked()))
        self.cb_thumb.setChecked(settings.get("embed_thumb", self.cb_thumb.isChecked()))
        self.cb_subs.setChecked(settings.get("subtitles", self.cb_subs.isChecked()))
        self._set_combo(self.subtitle_format_cb, settings.get("subtitle_format", self.subtitle_format_cb.currentText()))
        self._set_combo(self.subtitle_lang_cb, settings.get("subtitle_lang", self.subtitle_lang_cb.currentText()))
        self.max_dl_spin.setValue(int(settings.get("max_parallel", self.max_dl_spin.value())))
        self._sync_quality_chip()

    def _set_combo(self, combo: QComboBox, value: str):
        idx = combo.findText(value)
        if idx >= 0:
            combo.setCurrentIndex(idx)

    # ── public API ──────────────────────────────────────────────────────────
    def set_current_url(self, url: str, title: str = ""):
        self._current_url = url
        self._current_title = title
        self._cfg_full_title = title or "—"
        self._cfg_title.setToolTip(title)
        self._refresh_cfg_title()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._refresh_cfg_title()

    def _refresh_cfg_title(self):
        self._cfg_title.setText(
            elide_text(self._cfg_full_title, self._cfg_title.font(),
                       max(40, self._cfg_title.width() - 4)))

    def add_download_item(self, dl_id: str, title: str, quality: str, path: str) -> DownloadItemWidget:
        if self._empty_lbl.isVisible():
            self._empty_lbl.hide()
        item = DownloadItemWidget(dl_id, title, quality, path)
        self._dl_layout.insertWidget(self._dl_layout.count() - 1, item)
        self._items[dl_id] = item
        self._queue_count.setText(f"{len(self._items)} items")
        # Switch to downloads tab
        self._tab_bar.setCurrentIndex(0)
        return item

    def get_item(self, dl_id: str) -> Optional[DownloadItemWidget]:
        return self._items.get(dl_id)

    def clear_completed(self) -> int:
        removed = 0
        for dl_id, item in list(self._items.items()):
            if not item._done:
                continue
            self._dl_layout.removeWidget(item)
            item.deleteLater()
            self._items.pop(dl_id, None)
            removed += 1
        self._queue_count.setText(f"{len(self._items)} items")
        if not self._items:
            self._empty_lbl.show()
        return removed

    def get_active_count(self) -> int:
        """Count of currently running (not done) download items."""
        return sum(
            1 for item in self._items.values()
            if not item._done
        )

    def get_max_parallel(self) -> int:
        return self.max_dl_spin.value()



# ══════════════════════════════════════════════════════════════════════════════
#  STATUS BAR
# ══════════════════════════════════════════════════════════════════════════════
class AppStatusBar(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(26)
        self._build()

    def _build(self):
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 0, 12, 0)
        lay.setSpacing(0)

        self._status_lbl = self._seg("💬 Ready")
        self._status_lbl.setMinimumWidth(120)
        self._status_lbl.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        lay.addWidget(self._status_lbl, 1)
        lay.addWidget(make_sep(True))

        self._speed_lbl  = self._seg("⚡ 0 MB/s", Theme.YELLOW)
        lay.addWidget(self._speed_lbl)
        lay.addWidget(make_sep(True))

        self._active_lbl = self._seg("📊 0 downloads", Theme.CYAN)
        lay.addWidget(self._active_lbl)
        lay.addWidget(make_sep(True))

        self._queue_lbl = self._seg("Queue: 0 pending")
        lay.addWidget(self._queue_lbl)
        lay.addStretch()

        # Pulsing dot
        self._dot = QLabel("●")
        self._dot.setStyleSheet("color: rgb(0,255,136); font-size: 10pt; background: transparent;")
        lay.addWidget(self._dot)
        lay.addSpacing(4)
        self._conn_lbl = self._seg("Connected", Theme.GREEN)
        lay.addWidget(self._conn_lbl)

        self._dot_timer = QTimer(self)
        self._dot_timer.timeout.connect(self._pulse_dot)
        self._dot_timer.start(700)
        self._dot_bright = True

    def _seg(self, text: str, color: QColor = None) -> QLabel:
        c = color or Theme.TEXT_2
        lbl = QLabel(text)
        lbl.setFont(QFont(Theme.FONT_MONO, 8))
        lbl.setStyleSheet(f"color: rgba({c.red()},{c.green()},{c.blue()},{c.alpha()}); padding: 0 10px; background: transparent;")
        lbl.setMinimumWidth(0)
        return lbl

    def _pulse_dot(self):
        self._dot_bright = not self._dot_bright
        a = 255 if self._dot_bright else 120
        self._dot.setStyleSheet(f"color: rgba(0,255,136,{a}); font-size: 10pt; background: transparent;")

    def set_status(self, text: str):
        text = f"💬 {text}"
        self._status_lbl.setToolTip(text)
        self._status_lbl.setText(elide_text(text, self._status_lbl.font(),
                                            max(60, self._status_lbl.width() - 8)))
    def set_speed(self, mb: float):  self._speed_lbl.setText(f"⚡ {mb:.1f} MB/s")
    def set_active(self, n: int):    self._active_lbl.setText(f"📊 {n} downloads")
    def set_queued(self, n: int):    self._queue_lbl.setText(f"Queue: {n} pending")

    def paintEvent(self, event):
        p = QPainter(self)
        p.fillRect(QRectF(self.rect()), QColor(255, 255, 255, 5))
        p.setPen(QPen(Theme.BORDER, 1))
        p.drawLine(0, 0, self.width(), 0)
        p.end()


# ══════════════════════════════════════════════════════════════════════════════
#  MAIN WINDOW
# ══════════════════════════════════════════════════════════════════════════════
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("NovaDL — Video Downloader")
        self.setMinimumSize(1100, 720)
        self.resize(1200, 760)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint |
                             Qt.WindowType.Window)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, False)

        self._workers: dict[str, DownloadWorker] = {}
        self._worker_speeds: dict[str, float] = {}
        self._active_count = 0
        self._dl_counter = 0
        self._fetch_worker: Optional[FetchInfoWorker] = None
        self._thumb_workers: list[ThumbnailFetchWorker] = []
        self._current_preview_url = ""
        self._pending_queue: list[dict] = []    # v3.0 auto-queue buffer
        self._history = HistoryManager()        # v3.0 history
        self._last_cfg: Optional[dict] = None   # for retry support
        self._sidebar_compact = False
        self._speed_graph_visible = True

        self._build_ui()
        self._connect_signals()
        self._setup_shortcuts()

        # Speed aggregation timer
        self._stats_timer = QTimer(self)
        self._stats_timer.timeout.connect(self._update_stats)
        self._stats_timer.start(500)

        # Load existing history after UI is ready
        QTimer.singleShot(200, self._restore_history)


    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Dark space gradient background via stylesheet
        # Only target the central widget directly to avoid cascading
        central.setObjectName("CentralWidget")
        central.setStyleSheet("""
            QWidget#CentralWidget {
                background: qlineargradient(
                    x1:0, y1:0, x2:1, y2:1,
                    stop:0 #0a0a1a, stop:0.5 #0d0d22, stop:1 #1a1a2e
                );
            }
        """)

        # Title bar
        self.title_bar = TitleBar(self)
        root.addWidget(self.title_bar)

        # Menu bar
        self.menu_bar_w = AppMenuBar()
        root.addWidget(self.menu_bar_w)

        # URL bar
        self.url_bar = UrlBar()
        root.addWidget(self.url_bar)

        # Main content (left + right panels)
        content = QWidget()
        content.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        c_lay = QHBoxLayout(content)
        c_lay.setContentsMargins(0, 0, 0, 0)
        c_lay.setSpacing(0)

        self.left_panel  = LeftPanel()
        self.right_panel = RightPanel()
        c_lay.addWidget(self.left_panel)
        c_lay.addWidget(self.right_panel, 1)   # right panel takes remaining space
        root.addWidget(content, 1)

        # Status bar
        self.status_bar_w = AppStatusBar()
        root.addWidget(self.status_bar_w)


    def _connect_signals(self):
        self.url_bar.fetch_requested.connect(self._on_fetch)
        self.right_panel.download_requested.connect(self._on_download)
        self.right_panel.history_clear_requested.connect(self._clear_history)
        self.menu_bar_w.action_requested.connect(self._on_menu_action)

    def _setup_shortcuts(self):
        from PyQt6.QtGui import QKeySequence, QShortcut
        QShortcut(QKeySequence("Ctrl+V"), self,
                  activated=self._paste_and_fetch)
        QShortcut(QKeySequence("Ctrl+D"), self,
                  activated=self.right_panel.dl_btn.click)
        QShortcut(QKeySequence("Escape"), self,
                  activated=lambda: self.url_bar.url_edit.clear())

    def _paste_and_fetch(self):
        url = QApplication.clipboard().text().strip()
        if url:
            self.url_bar.url_edit.setText(url)
            self._on_fetch(url)

    def _restore_history(self):
        for entry in self._history.all():
            self.right_panel.add_history_item(entry)

    def _on_menu_action(self, action: str):
        if action == "New URL":
            self.url_bar.url_edit.clear()
            self.url_bar.url_edit.setEnabled(True)
            self.right_panel.set_current_url("", "")
            self.left_panel.clear_video_info()
            self.status_bar_w.set_status("Ready for a new URL")
        elif action == "Paste URL":
            self._paste_and_fetch()
        elif action in {"Download Options", "Settings"}:
            self._open_settings()
        elif action == "Open Download Folder":
            self._open_folder(self.right_panel.path_edit.text())
        elif action == "Start Queue":
            self._drain_queue()
            self.status_bar_w.set_status(
                "Queue started" if self._workers else "Queue is empty")
        elif action == "Pause All":
            self._pause_all()
        elif action == "Clear Completed":
            removed = self.right_panel.clear_completed()
            self.status_bar_w.set_status(f"Cleared {removed} completed download(s)")
        elif action == "Compact Sidebar":
            self._sidebar_compact = not self._sidebar_compact
            self.left_panel.set_compact(self._sidebar_compact)
            self.status_bar_w.set_status(
                "Compact sidebar enabled" if self._sidebar_compact else "Compact sidebar disabled")
        elif action == "Show Speed Graph":
            self._speed_graph_visible = not self._speed_graph_visible
            self.left_panel.set_speed_graph_visible(self._speed_graph_visible)
            self.status_bar_w.set_status(
                "Speed graph shown" if self._speed_graph_visible else "Speed graph hidden")
        elif action == "Reset Layout":
            self._sidebar_compact = False
            self._speed_graph_visible = True
            self.left_panel.set_compact(False)
            self.left_panel.set_speed_graph_visible(True)
            self.resize(1200, 760)
            self.status_bar_w.set_status("Layout reset")
        elif action == "Keyboard Shortcuts":
            QMessageBox.information(
                self, "Keyboard Shortcuts",
                "Ctrl+V  Paste URL and fetch\n"
                "Ctrl+D  Start download\n"
                "Esc     Clear URL field")
        elif action == "Exit":
            self.close()
        elif action == "About NovaDL":
            QMessageBox.information(
                self, "About NovaDL",
                "NovaDL v3.0.0 Ultra Edition\n\n"
                "PyQt6 video downloader powered by yt-dlp.\n\n"
                "New in v3.0:\n"
                " • Audio extraction (MP3/AAC/FLAC/WAV/OPUS)\n"
                " • Download History panel\n"
                " • In-app toast notifications\n"
                " • Concurrent download limit\n"
                " • Retry on error\n"
                " • Keyboard shortcuts (Ctrl+V, Ctrl+D)")
        elif action in {"Theme", "Network"}:
            QMessageBox.information(self, action, f"{action} settings are handled in Download Options for now.")


    def _open_settings(self):
        dlg = SettingsDialog(self.right_panel.settings(), self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.right_panel.apply_settings(dlg.settings())
            self.status_bar_w.set_status("Settings updated")

    # ── Fetch ────────────────────────────────────────────────────────────────
    def _on_fetch(self, url: str):
        self.status_bar_w.set_status("Fetching video info…")
        self.url_bar.url_edit.setEnabled(False)

        if not HAS_YTDLP:
            # Demo mode — fill fake data
            fake = {
                "title":    "The Secret of Galaxy",
                "uploader": "Cosmic Studios",
                "duration": 2730,
                "platform": "Web",
                "thumbnail": "",
                "url":      url,
            }
            self._on_info_ready(fake)
            return

        self._fetch_worker = FetchInfoWorker(url)
        self._fetch_worker.info_ready.connect(self._on_info_ready)
        self._fetch_worker.error.connect(self._on_fetch_error)
        self._fetch_worker.start()

    def _on_info_ready(self, info: dict):
        self.url_bar.url_edit.setEnabled(True)
        self.left_panel.set_video_info(info)
        self._load_video_preview(info.get("thumbnail", ""))
        self.right_panel.set_current_url(
            info.get("url", self.url_bar.url_edit.text()),
            info.get("title", ""))
        self.status_bar_w.set_status("Ready — press Download Now")

    def _load_video_preview(self, thumbnail_url: str):
        self._current_preview_url = thumbnail_url or ""
        if not thumbnail_url:
            self.left_panel.thumb.clear()
            return

        self.left_panel.thumb.setLoading(True)
        worker = ThumbnailFetchWorker(thumbnail_url, self)
        self._thumb_workers.append(worker)
        worker.data_ready.connect(self._on_preview_ready)
        worker.error.connect(self._on_preview_error)
        worker.finished.connect(lambda w=worker: self._thumb_workers.remove(w)
                                if w in self._thumb_workers else None)
        worker.start()

    def _on_preview_ready(self, url: str, data: bytes):
        if url != self._current_preview_url:
            return

        px = QPixmap()
        if px.loadFromData(data):
            self.left_panel.thumb.setPixmap(px)
        else:
            self.left_panel.thumb.clear()

    def _on_preview_error(self, url: str, msg: str):
        if url == self._current_preview_url:
            self.left_panel.thumb.clear()

    def _on_fetch_error(self, msg: str):
        self.url_bar.url_edit.setEnabled(True)
        self.status_bar_w.set_status(f"Fetch error: {msg[:60]}")
        QMessageBox.critical(self, "Fetch Error", msg)

    # ── Download ─────────────────────────────────────────────────────────────
    def _on_download(self, cfg: dict):
        # Enforce concurrent limit → queue overflow
        max_p = self.right_panel.get_max_parallel()
        if len(self._workers) >= max_p:
            self._pending_queue.append(cfg)
            self.status_bar_w.set_queued(len(self._pending_queue))
            title = cfg.get("title", "item")[:35]
            show_toast(self, f"⌛ Queued: {title}…",
                       icon="⌛", color=Theme.YELLOW, duration=2500)
            return
        self._start_download(cfg)

    def _start_download(self, cfg: dict):
        self._dl_counter += 1
        dl_id = f"dl_{self._dl_counter}"

        title = cfg.get("title") or (self.url_bar.url_edit.text()
                                     .replace("https://", "")
                                     .replace("http://", "")[:55])

        item = self.right_panel.add_download_item(
            dl_id, title, cfg["quality"], cfg["save_dir"])
        item.pause_clicked.connect(self._toggle_pause)
        item.cancel_clicked.connect(self._cancel_download)
        item.open_clicked.connect(self._open_file)
        item.retry_clicked.connect(self._retry_download)  # v3.0
        item._cfg = cfg  # store for retry

        worker = DownloadWorker(
            dl_id, cfg["url"], cfg["quality"], cfg["format"],
            cfg["save_dir"], cfg["options"])
        worker.progress.connect(self._on_progress)
        worker.finished.connect(self._on_finished)
        worker.error.connect(self._on_error)
        worker.start()
        self._workers[dl_id] = worker

        self._active_count += 1
        self.status_bar_w.set_active(self._active_count)
        self.status_bar_w.set_status(f"Downloading… ({self._active_count} active)")


    def _on_progress(self, dl_id: str, pct: int, dl: str, tot: str, spd: str, eta: str):
        item = self.right_panel.get_item(dl_id)
        if item:
            item.update_progress(pct, dl, tot, spd, eta)
        self._worker_speeds[dl_id] = self._parse_speed_mbps(spd)

    def _on_finished(self, dl_id: str, filepath: str):
        item = self.right_panel.get_item(dl_id)
        if item:
            item.mark_complete(filepath)
            # Record to history
            cfg = getattr(item, "_cfg", {})
            entry = {
                "title":    item._title,
                "url":      cfg.get("url", ""),
                "quality":  cfg.get("quality", ""),
                "format":   cfg.get("format", ""),
                "filepath": filepath,
                "date":     datetime.now().strftime("%Y-%m-%d %H:%M"),
            }
            self._history.add(
                entry["title"], entry["url"],
                entry["quality"], entry["format"], filepath)
            self.right_panel.add_history_item(entry)
            show_toast(self,
                       f"✓ Done: {item._title[:40]}…",
                       icon="✓", color=Theme.GREEN)
            if HAS_PLYER:
                try:
                    _plyer_notify.notify(
                        title="NovaDL — Download Complete",
                        message=item._title[:80],
                        timeout=4)
                except Exception:
                    pass
        self._workers.pop(dl_id, None)
        self._worker_speeds.pop(dl_id, None)
        self._active_count = max(0, self._active_count - 1)
        self.status_bar_w.set_active(self._active_count)
        self.status_bar_w.set_status("Download complete!")
        # Drain pending queue
        self._drain_queue()

    def _on_error(self, dl_id: str, msg: str):
        item = self.right_panel.get_item(dl_id)
        if item:
            if msg == "Cancelled":
                item.mark_cancelled()
                show_toast(self, "Cancelled download",
                           icon="!", color=Theme.YELLOW, duration=2500)
            else:
                item.mark_error(msg)
                show_toast(self, f"✕ Error: {msg[:45]}",
                           icon="✕", color=Theme.RED, duration=5000)
        self._workers.pop(dl_id, None)
        self._worker_speeds.pop(dl_id, None)
        self._active_count = max(0, self._active_count - 1)
        self.status_bar_w.set_active(self._active_count)
        self.status_bar_w.set_status(f"Error: {msg[:60]}")
        self._drain_queue()

    def _retry_download(self, dl_id: str):
        """Re-start a failed download with the same config."""
        item = self.right_panel.get_item(dl_id)
        if not item:
            return
        cfg = getattr(item, "_cfg", None)
        if cfg:
            self._on_download(cfg)

    def _drain_queue(self):
        """Start next pending download if under concurrent limit."""
        max_p = self.right_panel.get_max_parallel()
        while self._pending_queue and len(self._workers) < max_p:
            next_cfg = self._pending_queue.pop(0)
            self.status_bar_w.set_queued(len(self._pending_queue))
            self._start_download(next_cfg)


    def _toggle_pause(self, dl_id: str):
        w = self._workers.get(dl_id)
        if w:
            paused = w.toggle_pause()
            item = self.right_panel.get_item(dl_id)
            if item:
                item.set_paused(paused)

    def _pause_all(self):
        running = list(self._workers.items())
        if not running:
            self.status_bar_w.set_status("No active downloads to pause")
            return
        pause = any(not worker.is_paused() for _, worker in running)
        for dl_id, worker in running:
            worker.set_paused(pause)
            item = self.right_panel.get_item(dl_id)
            if item:
                item.set_paused(pause)
        self.status_bar_w.set_status("Downloads paused" if pause else "Downloads resumed")

    def _cancel_download(self, dl_id: str):
        w = self._workers.get(dl_id)
        if w:
            w.cancel()

    def _open_file(self, path: str):
        self._open_folder(str(Path(path).parent))

    def _open_folder(self, path: str):
        import subprocess, platform
        try:
            if platform.system() == "Windows":
                os.startfile(path)
            elif platform.system() == "Darwin":
                subprocess.Popen(["open", path])
            else:
                subprocess.Popen(["xdg-open", path])
        except Exception:
            pass

    # ── Stats aggregation ─────────────────────────────────────────────────
    def _update_stats(self):
        total_speed = sum(self._worker_speeds.values())
        self.left_panel.update_stats(len(self._workers), total_speed, len(self._pending_queue))
        self.status_bar_w.set_speed(total_speed)
        self.status_bar_w.set_queued(len(self._pending_queue))

    def _clear_history(self):
        self._history.clear()
        self.right_panel.clear_history_ui()
        self.status_bar_w.set_status("History cleared")

    def _parse_speed_mbps(self, text: str) -> float:
        if not text or text == "—":
            return 0.0
        match = re.search(r"([\d.]+)\s*([KMGT]?i?B)/s", text, re.IGNORECASE)
        if not match:
            return 0.0
        value = float(match.group(1))
        unit = match.group(2).lower()
        factor = {
            "kb": 1 / 1024, "kib": 1 / 1024,
            "mb": 1, "mib": 1,
            "gb": 1024, "gib": 1024,
            "tb": 1024 * 1024, "tib": 1024 * 1024,
        }.get(unit, 1)
        return value * factor

    # ── Window drag / resize (frameless) ────────────────────────────────────
    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = e.globalPosition().toPoint()

    def mouseMoveEvent(self, e):
        if hasattr(self, "_drag_pos") and e.buttons() == Qt.MouseButton.LeftButton:
            self.move(self.pos() + e.globalPosition().toPoint() - self._drag_pos)
            self._drag_pos = e.globalPosition().toPoint()

    def closeEvent(self, event):
        for w in self._workers.values():
            w.cancel()
            w.wait(1000)
        event.accept()


# ══════════════════════════════════════════════════════════════════════════════
#  ENTRY POINT
# ══════════════════════════════════════════════════════════════════════════════
def main():
    # High-DPI — must be set BEFORE QApplication is created
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)

    app = QApplication(sys.argv)
    app.setApplicationName("NovaDL")
    app.setApplicationVersion("3.0.0")


    # Global palette
    pal = QPalette()
    pal.setColor(QPalette.ColorRole.Window,     Theme.BG_DEEP)
    pal.setColor(QPalette.ColorRole.WindowText, Theme.TEXT_1)
    pal.setColor(QPalette.ColorRole.Base,       Theme.BG_MID)
    pal.setColor(QPalette.ColorRole.Text,       Theme.TEXT_1)
    pal.setColor(QPalette.ColorRole.Button,     Theme.BG_CARD)
    pal.setColor(QPalette.ColorRole.ButtonText, Theme.TEXT_1)
    pal.setColor(QPalette.ColorRole.Highlight,  Theme.CYAN)
    app.setPalette(pal)

    win = MainWindow()
    win.show()

    if not HAS_YTDLP:
        QTimer.singleShot(600, lambda: QMessageBox.information(
            win, "yt-dlp not found",
            "Install yt-dlp to enable actual downloads:\n\n"
            "    pip install yt-dlp\n\n"
            "The app runs in demo/UI mode right now."
        ))

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
