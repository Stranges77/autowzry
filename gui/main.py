# -*- coding: utf-8 -*-
"""
autowzry 可视化启动器（PySide6）。

设计原则：
  - 不改动 wzry.py 的自动化逻辑；
  - GUI 用子进程启动原脚本，通过 stdout 实时解析局数/阶段/用时；
  - 英雄与人机难度写入 configs/WZRY.0.运行模式.txt 末尾的 GUI 管理块。
"""
from __future__ import annotations

import os
import re
import sys
import time
import traceback
import io
from collections import deque
from pathlib import Path
from typing import Deque, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PySide6.QtCore import (  # noqa: E402
    QEvent,
    QModelIndex,
    QObject,
    QPoint,
    QRectF,
    QStringListModel,
    Qt,
    QThread,
    QTimer,
    QUrl,
    Signal,
)
from PySide6.QtGui import (  # noqa: E402
    QColor,
    QDesktopServices,
    QFont,
    QFontDatabase,
    QIcon,
    QImage,
    QPainter,
    QPainterPath,
    QPalette,
    QPen,
    QPixmap,
    QSyntaxHighlighter,
    QTextCharFormat,
    QTextOption,
)
from PySide6.QtWidgets import (  # noqa: E402
    QApplication,
    QCheckBox,
    QComboBox,
    QCompleter,
    QDialog,
    QFileDialog,
    QFrame,
    QGraphicsDropShadowEffect,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListView,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QStatusBar,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QVBoxLayout,
    QWidget,
)

from PIL import Image  # noqa: E402

from gui.config_store import (  # noqa: E402
    BACKUP_NONE_LABEL,
    DEFAULT_HERO,
    DIFFICULTY_OPTIONS,
    difficulty_name,
    get_project_root,
    get_runtime_dir,
    hero_card_path,
    load_heroes,
    load_runtime_paths,
    read_run_mode,
    save_runtime_paths,
    search_hero_names,
    write_run_mode,
)
from gui.log_parser import LogParser, RunState, is_key_line, read_stats_file  # noqa: E402
from gui.hero_library import (  # noqa: E402
    DuplicateHeroError,
    HeroLibraryError,
    clamp_square_box,
    crop_square,
    default_crop_size,
    hero_exists,
    mean_saturation,
    open_image_bytes,
    open_image_file,
    save_hero_card,
)
from gui.runner import (  # noqa: E402
    ScriptRunner,
    adb_connect,
    adb_disconnect,
    adb_screencap,
    find_running_script_pids,
    is_emulator_connected,
    list_adb_devices,
)


_GUI_ASSETS = Path(__file__).resolve().parent / "assets"


def load_app_icon() -> QIcon:
    for name in ("autowzry.ico", "autowzry-256.png", "autowzry.svg"):
        path = _GUI_ASSETS / name
        if path.is_file():
            return QIcon(str(path))
    return QIcon()


def set_windows_app_id() -> None:
    """让 Windows 任务栏使用本程序图标，而不是 pythonw.exe 的图标。"""
    if sys.platform != "win32":
        return
    try:
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            "autowzry.desktop"
        )
    except Exception:
        pass


APP_QSS = """
QMainWindow#mainWindow, QWidget#root {
    background: #0b1117;
}
QLabel {
    color: #e8eef5;
}
QFrame#headerBar {
    background: #121e2a;
    border: 1px solid #273b4e;
    border-radius: 14px;
}
QPushButton#deviceChip {
    background: #121e2a;
    border: 1px solid #2f475d;
    border-radius: 17px;
    padding: 6px 16px;
    color: #dbe6f2;
    font-weight: 600;
}
QPushButton#deviceChip:hover {
    background: #182a3b;
    border-color: #42698c;
}
QPushButton#deviceChip[state="connected"] {
    color: #86efac;
    background: #10261c;
    border-color: #24573f;
}
QPushButton#deviceChip[state="disconnected"] {
    color: #fca5a5;
    background: #2a1a1f;
    border-color: #5b2b34;
}
QPushButton#deviceChip[state="checking"] {
    color: #fbbf24;
    background: #2a2113;
    border-color: #5b4724;
}
QPushButton#deviceChip[state="paused"] {
    color: #cbd5e1;
    background: #182532;
    border-color: #3a4d5f;
}
QPushButton#connectAction {
    background: #2f6feb;
    border: 1px solid #3b82f6;
    border-radius: 17px;
    padding: 6px 16px;
    color: #ffffff;
    font-weight: 600;
}
QPushButton#connectAction:hover {
    background: #3b82f6;
    border-color: #5b9bfa;
}
QPushButton#connectAction:pressed {
    background: #2563eb;
}
QPushButton#connectAction[state="connected"] {
    background: #1b2a39;
    border-color: #3c566d;
    color: #dbe6f2;
}
QPushButton#connectAction[state="connected"]:hover {
    background: #24384c;
    border-color: #4d6d8a;
}
QPushButton#connectAction:disabled {
    color: #576a7c;
    background: #101923;
    border-color: #1c2a37;
}
QFrame#devicePanel, QFrame#fallbackPanel {
    background: #111c27;
    border: 1px solid #283f54;
    border-radius: 12px;
}
QLabel#panelDescription {
    color: #9fb2c5;
    font-size: 12px;
}
QPushButton#panelClose {
    background: transparent;
    border: none;
    border-radius: 6px;
    color: #8ea2b7;
    padding: 0;
    font-weight: 700;
}
QPushButton#panelClose:hover {
    background: #1d3042;
    color: #eef4fa;
}
QLabel#panelHint {
    color: #7f94aa;
    font-size: 11px;
}
QLabel#appTitle {
    font-size: 23px;
    font-weight: 700;
    color: #f4f8fc;
}
QLabel#appSubtitle {
    color: #8fa2b7;
    font-size: 12px;
}
QFrame#card {
    background: #15222f;
    border: 1px solid #273b4e;
    border-radius: 12px;
}
QLabel#cardTitle {
    color: #8ea1b6;
    font-size: 12px;
}
QLabel#cardValue {
    color: #f4f8fc;
    font-size: 21px;
    font-weight: 700;
}
QLabel#heroPreview {
    background: transparent;
    border: none;
    color: #6f8296;
}
QLabel#configStatus {
    color: #8ea1b6;
}
QLabel#toastBanner {
    background: #172635;
    border: 1px solid #3a5874;
    border-radius: 12px;
    color: #dbeafe;
    padding: 10px 18px;
    font-size: 13px;
    font-weight: 600;
}
QLabel#toastBanner[kind="success"] {
    background: #10261c;
    border-color: #2d6a4b;
    color: #bbf7d0;
}
QLabel#toastBanner[kind="error"] {
    background: #2b1c22;
    border-color: #6b3541;
    color: #fecdd3;
}
QLabel#toastBanner[kind="warning"] {
    background: #2a2417;
    border-color: #6b5a2e;
    color: #fde68a;
}
QFrame#sectionCard {
    background: #111c27;
    border: 1px solid #24384b;
    border-radius: 12px;
}
QLabel#sectionTitle {
    color: #eef4fa;
    font-size: 14px;
    font-weight: 700;
}
QLabel#sectionHint {
    color: #7f94aa;
    font-size: 11px;
    font-weight: 400;
}
QFrame#sectionDivider {
    background: #223345;
    border: none;
}
QLabel#fieldLabel {
    color: #92a6ba;
    font-size: 12px;
    font-weight: 500;
}
QComboBox {
    combobox-popup: 0;
    background: #0e1924;
    border: 1px solid #30465c;
    border-radius: 9px;
    padding: 8px 38px 8px 12px;
    min-height: 24px;
    color: #eef4fa;
    selection-background-color: #204466;
    selection-color: #f5faff;
}
QComboBox:hover {
    background: #112131;
    border-color: #467fb5;
}
QComboBox:focus, QComboBox:on {
    background: #122435;
    border-color: #4f8ff7;
}
QComboBox:disabled {
    color: #5d6f80;
    background: #0d141b;
    border-color: #1f2c39;
}
QComboBox[invalid="true"] {
    background: #24171b;
    border-color: #ef4444;
}
QComboBox::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 32px;
    border: none;
    background: transparent;
}
QComboBox::down-arrow {
    image: url("__CHEVRON__");
    width: 14px;
    height: 14px;
}
QComboBox QLineEdit {
    background: transparent;
    border: none;
    padding: 0;
    margin: 0;
    color: #edf3f9;
    selection-background-color: #2563eb;
    selection-color: #ffffff;
}
QDialog QLineEdit, QDialog QSpinBox {
    background: #0e1924;
    border: 1px solid #30465c;
    border-radius: 8px;
    padding: 6px 10px;
    color: #eef4fa;
    selection-background-color: #2563eb;
    selection-color: #ffffff;
    min-height: 24px;
}
QDialog QLineEdit:focus, QDialog QSpinBox:focus {
    border-color: #4f8ff7;
}
QComboBoxPrivateContainer {
    background-color: #0b1117;
    border: none;
}
QComboBox QAbstractItemView, QAbstractItemView {
    background-color: #142636;
    border: 1px solid #3a5874;
    border-radius: 10px;
    padding: 6px;
    color: #e6eef6;
    outline: 0;
    selection-background-color: #204466;
    selection-color: #f5faff;
}
QAbstractItemView::item {
    min-height: 25px;
    padding: 0 10px;
    margin: 6px;
    border-radius: 6px;
    color: #dbe6f2;
}
QAbstractItemView::item:hover {
    background-color: #1c3348;
}
QAbstractItemView::item:selected {
    background-color: #204466;
    color: #f5faff;
}
QListView#comboPopupList {
    background-color: #142636;
    border: 1px solid #3a5874;
    border-radius: 10px;
    padding: 0;
    outline: 0;
    selection-background-color: #204466;
    selection-color: #f5faff;
}
QListView#comboPopupList::item {
    min-height: 25px;
    margin: 6px;
    padding: 0 10px;
    border-radius: 6px;
    color: #dbe6f2;
}
QListView#comboPopupList::item:hover {
    background-color: #1c3348;
}
QListView#comboPopupList::item:selected {
    background-color: #204466;
    color: #f5faff;
}
QPushButton {
    background: #172431;
    border: 1px solid #30465b;
    border-radius: 9px;
    padding: 8px 16px;
    color: #e8f0f8;
    font-weight: 600;
}
QPushButton:hover {
    background: #203345;
    border-color: #3e5b77;
}
QPushButton:pressed {
    background: #14202b;
}
QPushButton:disabled {
    color: #576a7c;
    background: #101923;
    border-color: #1c2a37;
}
QPushButton#primary {
    background: #2f6feb;
    border-color: #3b82f6;
    color: #ffffff;
}
QPushButton#primary:hover {
    background: #3b82f6;
}
QPushButton#primary:pressed {
    background: #2563eb;
}
QPushButton#tonal {
    background: #1a2f49;
    border-color: #2e5177;
    color: #dbeafe;
}
QPushButton#tonal:hover {
    background: #213b59;
    border-color: #3e6f9f;
}
QPushButton#tonal:pressed {
    background: #16283e;
}
QPushButton#warning {
    background: #2b2213;
    border-color: #6b5226;
    color: #fbbf24;
}
QPushButton#warning:hover {
    background: #392d18;
    border-color: #8a6a30;
}
QPushButton#danger {
    background: #321c22;
    border-color: #6b2c36;
    color: #fca5a5;
}
QPushButton#danger:hover {
    background: #42232b;
    border-color: #8a3845;
}
QPushButton#primary:disabled, QPushButton#tonal:disabled,
QPushButton#warning:disabled, QPushButton#danger:disabled {
    color: #576a7c;
    background: #101923;
    border-color: #1c2a37;
}
QPlainTextEdit#logView {
    background: #0a1118;
    border: 1px solid #243648;
    border-radius: 10px;
    padding: 4px 6px;
    color: #c8d4e0;
    selection-background-color: #2563eb;
}
QCheckBox {
    color: #b9c8d7;
    spacing: 8px;
}
QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border: 1px solid #3b5065;
    border-radius: 5px;
    background: #0b141c;
}
QCheckBox::indicator:hover {
    border-color: #4f8ff7;
}
QCheckBox::indicator:checked {
    border-color: #2563eb;
    background: #2563eb;
    image: url("__CHECK__");
}
QScrollBar:vertical {
    background: transparent;
    width: 10px;
    margin: 3px 2px 3px 0;
}
QScrollBar::handle:vertical {
    background: #2e4154;
    min-height: 32px;
    border-radius: 4px;
}
QScrollBar::handle:vertical:hover {
    background: #405a72;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
    background: transparent;
}
QStatusBar {
    color: #8ea1b6;
    background: #0d151d;
    border-top: 1px solid #1f2d3a;
}
QDialog#previewDialog {
    background: #0b1117;
}
QDialog#addHeroDialog {
    background: #0b1117;
}
QLabel#imagePick {
    background: #060a0e;
    border: 1px solid #263b4e;
    border-radius: 8px;
    color: #7f94aa;
}
QLabel#heroCropPreview {
    background: #060a0e;
    border: 1px solid #263b4e;
    border-radius: 8px;
    color: #7f94aa;
}
QLabel#heroAddHint {
    color: #8ea2b7;
    font-size: 12px;
}
QLabel#heroAddWarning {
    color: #fbbf24;
    font-size: 12px;
}
QLabel#validationError {
    color: #f87171;
    font-size: 12px;
}
QLabel#validationError[kind="warning"] {
    color: #fbbf24;
}
QLabel#previewInfo {
    color: #a6b8ca;
    font-size: 12px;
}
QLabel#previewImage {
    background: #060a0e;
    border: 1px solid #263b4e;
    border-radius: 8px;
}
QToolTip {
    background: #13202c;
    color: #e6eef6;
    border: 1px solid #33495e;
    padding: 4px 6px;
}
""".replace("__CHEVRON__", (_GUI_ASSETS / "chevron-down.svg").as_posix()) \
   .replace("__CHECK__", (_GUI_ASSETS / "check.svg").as_posix())


def fmt_duration(seconds: float) -> str:
    seconds = int(max(0, seconds))
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    if h > 0:
        return f"{h} 小时 {m:02d} 分"
    return f"{m:02d}:{s:02d}"


class StatusCard(QFrame):
    def __init__(self, title: str, value: str = "--", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("card")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setMinimumHeight(78)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 10, 14, 12)
        layout.setSpacing(2)
        self.title_label = QLabel(title)
        self.title_label.setObjectName("cardTitle")
        self.value_label = QLabel(value)
        self.value_label.setObjectName("cardValue")
        self.value_label.setMinimumHeight(28)
        layout.addWidget(self.title_label)
        layout.addWidget(self.value_label)

    def set_value(self, text: str, color: Optional[str] = None) -> None:
        self.value_label.setText(text)
        self.value_label.setStyleSheet(f"color: {color};" if color else "")


class SectionCard(QFrame):
    """带独立标题行和分隔线的区块卡片，替代 QGroupBox 的粗糙标题。"""

    def __init__(self, title: str, hint: str = "", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("sectionCard")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 12, 16, 14)
        outer.setSpacing(10)
        header = QHBoxLayout()
        header.setSpacing(8)
        title_label = QLabel(title)
        title_label.setObjectName("sectionTitle")
        header.addWidget(title_label)
        if hint:
            hint_label = QLabel(hint)
            hint_label.setObjectName("sectionHint")
            header.addWidget(hint_label)
        header.addStretch(1)
        outer.addLayout(header)
        divider = QFrame()
        divider.setObjectName("sectionDivider")
        divider.setFixedHeight(1)
        outer.addWidget(divider)
        self.content_layout = QVBoxLayout()
        self.content_layout.setContentsMargins(0, 0, 0, 0)
        self.content_layout.setSpacing(10)
        outer.addLayout(self.content_layout)


class ComboItemDelegate(QStyledItemDelegate):
    """OK-Script 风格的下拉项：选中项左侧带一条小强调条。"""

    def paint(self, painter, option, index) -> None:
        opt = QStyleOptionViewItem(option)
        selected = bool(opt.state & QStyle.StateFlag.State_Selected)
        if selected:
            # 关掉系统主题自带的选中标记，避免重复
            opt.palette.setColor(QPalette.ColorRole.Accent, Qt.GlobalColor.transparent)
        super().paint(painter, opt, index)
        if selected:
            painter.save()
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#5b9bfa"))
            rect = QRectF(opt.rect)
            marker = QRectF(
                rect.left() + 7,
                rect.top() + (rect.height() - 14) / 2,
                3,
                14,
            )
            painter.drawRoundedRect(marker, 1.5, 1.5)
            painter.restore()


class StyledComboBox(QComboBox):
    """Qt 的下拉弹窗外层是私有容器，需要在弹出时单独指定背景。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        view = QListView(self)
        view.setObjectName("comboPopupList")
        view.setUniformItemSizes(True)
        view.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.setView(view)
        view.setItemDelegate(ComboItemDelegate(view))

    def showPopup(self) -> None:  # noqa: N802
        super().showPopup()
        popup = self.view().window() if self.view() is not None else None
        if popup is not None:
            popup.setStyleSheet(
                "QComboBoxPrivateContainer {"
                " background-color: #0b1117;"
                " border: none;"
                "}"
            )
            self._place_popup(popup)

    def _place_popup(self, popup) -> None:
        """下拉列表与输入框之间留出 6px 空隙，避免贴在一起。"""
        anchor = self.rect().translated(self.mapToGlobal(QPoint(0, 0)))
        geo = popup.geometry()
        gap = 6
        x = anchor.left() + (anchor.width() - geo.width()) // 2
        y = geo.top()
        if geo.top() >= anchor.bottom():
            y = anchor.bottom() + 1 + gap
        elif geo.bottom() <= anchor.top():
            y = anchor.top() - geo.height() - gap
        screen = self.screen().availableGeometry() if self.screen() is not None else None
        if screen is not None:
            x = max(screen.left(), min(x, screen.right() - geo.width() + 1))
            y = max(screen.top(), min(y, screen.bottom() - geo.height() + 1))
        popup.setGeometry(x, y, geo.width(), geo.height())


class LogHighlighter(QSyntaxHighlighter):
    def __init__(self, document):
        super().__init__(document)
        self.rules: List[Tuple[re.Pattern, QTextCharFormat]] = []
        specs = [
            (r"第\s*\d+\s*局\s*开始", "#4ade80", True),
            (r"第\s*\d+\s*局\s*结束", "#60a5fa", True),
            (r"已选中\[", "#86efac", False),
            (r"匹配到\[", "#93c5fd", False),
            (r"闪退|Traceback|Error in single_execute|超时|失败", "#f87171", True),
            (r"\[GUI\]", "#fbbf24", False),
        ]
        for pattern, color, bold in specs:
            fmt = QTextCharFormat()
            fmt.setForeground(QColor(color))
            if bold:
                fmt.setFontWeight(QFont.Weight.Bold)
            self.rules.append((re.compile(pattern), fmt))

    def highlightBlock(self, text: str) -> None:
        for rx, fmt in self.rules:
            for match in rx.finditer(text):
                self.setFormat(match.start(), match.end() - match.start(), fmt)


class Bridge(QObject):
    line = Signal(str)
    state = Signal(object)
    finished = Signal(int)


class AdbWorker(QThread):
    result = Signal(bool, str, str, object)

    def __init__(self, adb_exe: str, serial: str, action: str = "check", parent=None):
        super().__init__(parent)
        self.adb_exe = adb_exe
        self.serial = serial
        self.action = action

    def run(self) -> None:
        note = ""
        if self.action == "disconnect":
            _, note = adb_disconnect(self.adb_exe, self.serial, timeout=5.0)
            connected = False
        else:
            if self.action == "connect":
                _, note = adb_connect(self.adb_exe, self.serial, timeout=8.0)
                if note:
                    time.sleep(0.4)
            connected = is_emulator_connected(self.adb_exe, self.serial, timeout=4.0)
        devices = list_adb_devices(self.adb_exe, timeout=4.0)
        self.result.emit(bool(connected), note, self.action, devices)


class ScreencapWorker(QThread):
    result = Signal(bool, bytes, str, str)

    def __init__(self, adb_exe: str, serial: str, parent=None):
        super().__init__(parent)
        self.adb_exe = adb_exe
        self.serial = serial

    def run(self) -> None:
        ok, data, err = adb_screencap(self.adb_exe, self.serial)
        self.result.emit(ok, data, err, self.serial)


class PreviewDialog(QDialog):
    """显示选中模拟器的实时截图，便于多开时确认有没有连错。"""

    def __init__(self, serial: str, pixmap: QPixmap, parent=None):
        super().__init__(parent)
        self.setObjectName("previewDialog")
        self.setWindowTitle(f"模拟器画面预览 · {serial}")
        self.setModal(False)
        self.resize(860, 560)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(10)
        info = QLabel(
            f"{serial}    ·    {pixmap.width()} × {pixmap.height()}    ·    请确认这是要运行脚本的模拟器"
        )
        info.setObjectName("previewInfo")
        layout.addWidget(info)
        self.image_label = QLabel()
        self.image_label.setObjectName("previewImage")
        self.image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.image_label.setMinimumSize(600, 338)
        self.image_label.setPixmap(
            pixmap.scaled(
                800,
                450,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )
        layout.addWidget(self.image_label, 1)
        bottom = QHBoxLayout()
        bottom.addStretch(1)
        close_btn = QPushButton("关闭")
        close_btn.clicked.connect(self.close)
        bottom.addWidget(close_btn)
        layout.addLayout(bottom)


class ImagePickLabel(QLabel):
    """显示截图并在点击时回传原始图片坐标。"""

    clicked = Signal(int, int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("imagePick")
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setMinimumSize(620, 340)
        self._orig_size = (1, 1)
        self._crop_box = None

    def set_display_pixmap(self, pixmap: QPixmap, orig_w: int, orig_h: int) -> None:
        self._orig_size = (max(1, orig_w), max(1, orig_h))
        self._crop_box = None
        self.setFixedSize(pixmap.width(), pixmap.height())
        self.setPixmap(pixmap)

    def set_crop_box(self, box) -> None:
        self._crop_box = box
        self.update()

    def mousePressEvent(self, event) -> None:  # noqa: N802
        pm = self.pixmap()
        if pm is None or pm.isNull():
            return
        sx = pm.width() / float(self._orig_size[0])
        sy = pm.height() / float(self._orig_size[1])
        x = int(event.position().x() / max(sx, 1e-6))
        y = int(event.position().y() / max(sy, 1e-6))
        x = max(0, min(x, self._orig_size[0] - 1))
        y = max(0, min(y, self._orig_size[1] - 1))
        self.clicked.emit(x, y)

    def paintEvent(self, event) -> None:  # noqa: N802
        super().paintEvent(event)
        if self._crop_box is None:
            return
        pm = self.pixmap()
        if pm is None or pm.isNull():
            return
        sx = pm.width() / float(self._orig_size[0])
        sy = pm.height() / float(self._orig_size[1])
        x1, y1, x2, y2 = self._crop_box
        rect = QRectF(x1 * sx, y1 * sy, (x2 - x1) * sx, (y2 - y1) * sy)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor("#5b9bfa"), 2))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(rect)
        painter.end()


class AddHeroDialog(QDialog):
    """从当前模拟器截图或本地截图裁剪新英雄头像，并写入卡片库。"""

    def __init__(
        self,
        project_root: Path,
        initial_image_bytes: Optional[bytes] = None,
        source_label: str = "",
        adb_exe: str = "",
        serial: str = "",
        parent=None,
    ):
        super().__init__(parent)
        self.project_root = Path(project_root)
        self.adb_exe = adb_exe
        self.serial = serial
        self.added_name: Optional[str] = None
        self.saved_warning = ""
        self._image = None
        self._crop_box = None
        self._click_point = None
        self._source = ""
        self._pending_overwrite_name = ""

        self.setObjectName("addHeroDialog")
        self.setWindowTitle("添加英雄卡片")
        self.setModal(True)
        self.resize(860, 720)
        self.setMinimumSize(760, 620)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(10)

        hint = QLabel(
            "在截图上点击新英雄的方形头像；请使用未选中、未变灰、没有战力/熟练度条幅的英雄卡片。"
        )
        hint.setObjectName("heroAddHint")
        hint.setWordWrap(True)
        root.addWidget(hint)

        toolbar = QHBoxLayout()
        toolbar.setSpacing(8)
        self.btn_capture = QPushButton("从模拟器重新截图")
        self.btn_capture.setEnabled(bool(self.adb_exe and self.serial))
        self.btn_capture.setToolTip("从当前选择的模拟器抓取一张 1920×1080 截图")
        self.btn_choose = QPushButton("选择本地截图…")
        self.source_label = QLabel("")
        self.source_label.setObjectName("heroAddHint")
        toolbar.addWidget(self.btn_capture)
        toolbar.addWidget(self.btn_choose)
        toolbar.addWidget(self.source_label, 1)
        root.addLayout(toolbar)

        self.image_label = ImagePickLabel()
        self.image_label.setText("请选择截图，或从模拟器重新截图")
        image_row = QHBoxLayout()
        image_row.addStretch(1)
        image_row.addWidget(self.image_label)
        image_row.addStretch(1)
        root.addLayout(image_row, 1)

        options = QHBoxLayout()
        options.setSpacing(10)
        options.addWidget(QLabel("英雄名"))
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("例如：朵莉亚")
        self.name_edit.setMaxLength(20)
        self.name_edit.setMinimumWidth(220)
        options.addWidget(self.name_edit)
        options.addSpacing(12)
        options.addWidget(QLabel("头像边长"))
        self.size_spin = QSpinBox()
        self.size_spin.setRange(24, 600)
        self.size_spin.setSuffix(" px")
        self.size_spin.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
        self.size_spin.setFixedWidth(100)
        self.size_spin.setValue(152)
        options.addWidget(self.size_spin)
        options.addStretch(1)
        self.crop_preview = QLabel("预览")
        self.crop_preview.setObjectName("heroCropPreview")
        self.crop_preview.setFixedSize(96, 96)
        self.crop_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        options.addWidget(self.crop_preview)
        root.addLayout(options)

        self.warning_label = QLabel("")
        self.warning_label.setObjectName("heroAddWarning")
        self.warning_label.setWordWrap(True)
        root.addWidget(self.warning_label)

        self.error_label = QLabel("")
        self.error_label.setObjectName("validationError")
        self.error_label.setWordWrap(True)
        self.error_label.hide()
        root.addWidget(self.error_label)

        bottom = QHBoxLayout()
        bottom.setSpacing(10)
        self.path_label = QLabel("")
        self.path_label.setObjectName("heroAddHint")
        bottom.addWidget(self.path_label, 1)
        self.btn_cancel = QPushButton("取消")
        self.btn_save = QPushButton("保存到英雄库")
        self.btn_save.setObjectName("primary")
        bottom.addWidget(self.btn_cancel)
        bottom.addWidget(self.btn_save)
        root.addLayout(bottom)

        self.btn_capture.clicked.connect(self._capture_emulator)
        self.btn_choose.clicked.connect(self._choose_file)
        self.btn_cancel.clicked.connect(self.reject)
        self.btn_save.clicked.connect(self._on_save)
        self.image_label.clicked.connect(self._on_image_clicked)
        self.size_spin.valueChanged.connect(self._on_size_changed)
        self.name_edit.textChanged.connect(self._on_name_changed)

        if initial_image_bytes:
            self._load_image_bytes(initial_image_bytes, source_label or "模拟器截图")

    def _set_error(self, message: str, kind: str = "error") -> None:
        self.error_label.setProperty("kind", kind)
        self.error_label.style().unpolish(self.error_label)
        self.error_label.style().polish(self.error_label)
        self.error_label.setText(message)
        self.error_label.show()

    def _clear_error(self) -> None:
        self.error_label.clear()
        self.error_label.hide()

    def _reset_overwrite_confirmation(self) -> None:
        self._pending_overwrite_name = ""
        self.btn_save.setText("保存到英雄库")

    def _on_name_changed(self, *_args) -> None:
        self._reset_overwrite_confirmation()
        self._clear_error()
        self._update_path_label()

    # ------------------------------------------------------------ image load
    def _load_image_bytes(self, data: bytes, source: str) -> None:
        try:
            image = open_image_bytes(data)
        except Exception as exc:
            self._set_error(f"无法解析截图：{exc}")
            return
        self._set_image(image, source)

    def _set_image(self, image, source: str) -> None:
        self._image = image
        self._source = source
        self._crop_box = None
        self._click_point = None
        self._reset_overwrite_confirmation()
        self._clear_error()
        w, h = image.width, image.height
        max_w, max_h = 780, 400
        scale = min(max_w / float(w), max_h / float(h), 2.0)
        display_w = max(1, int(round(w * scale)))
        display_h = max(1, int(round(h * scale)))
        rgb = image.tobytes()
        qimg = QImage(
            rgb,
            w,
            h,
            w * 3,
            QImage.Format.Format_RGB888,
        ).copy()
        pixmap = QPixmap.fromImage(qimg).scaled(
            display_w,
            display_h,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self.image_label.set_display_pixmap(pixmap, w, h)
        self.source_label.setText(f"来源：{source}（{w} × {h}）")
        size = default_crop_size(w, h)
        self.size_spin.blockSignals(True)
        self.size_spin.setRange(24, max(24, min(600, min(w, h))))
        self.size_spin.setValue(max(24, min(size, min(w, h))))
        self.size_spin.blockSignals(False)
        self.crop_preview.setPixmap(QPixmap())
        self.crop_preview.setText("预览")
        self.warning_label.setText("")
        # 已经是小尺寸方形头像时，直接选中整张图
        if w == h and w <= 300:
            size = min(600, w)
            self.size_spin.blockSignals(True)
            self.size_spin.setValue(size)
            self.size_spin.blockSignals(False)
            self._set_crop_box((0, 0, w, h))
        else:
            self._update_path_label()

    def _capture_emulator(self) -> None:
        if not self.adb_exe or not self.serial:
            self._set_error("当前没有可用的模拟器连接，请先连接模拟器。")
            return
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            ok, data, err = adb_screencap(self.adb_exe, self.serial)
        finally:
            QApplication.restoreOverrideCursor()
        if not ok:
            self._set_error(
                f"无法获取 {self.serial} 的画面。{err or ''}".strip()
            )
            return
        self._load_image_bytes(data, f"模拟器 {self.serial}")

    def _choose_file(self) -> None:
        start_dir = get_runtime_dir(self.project_root) / "cap"
        if not start_dir.is_dir():
            start_dir = self.project_root
        path, _ = QFileDialog.getOpenFileName(
            self,
            "选择英雄列表截图",
            str(start_dir),
            "图片 (*.png *.jpg *.jpeg *.bmp);;所有文件 (*)",
        )
        if not path:
            return
        try:
            image = open_image_file(path)
        except Exception as exc:
            self._set_error(f"图片无法读取：{exc}")
            return
        self._set_image(image, Path(path).name)

    # ------------------------------------------------------------ crop logic
    def _on_image_clicked(self, x: int, y: int) -> None:
        if self._image is None:
            return
        self._click_point = (x, y)
        box = clamp_square_box(
            x,
            y,
            self.size_spin.value(),
            self._image.width,
            self._image.height,
        )
        self._set_crop_box(box)

    def _on_size_changed(self, _value: int) -> None:
        if self._image is None:
            return
        center = self._click_point
        if center is None and self._crop_box is not None:
            x1, y1, x2, y2 = self._crop_box
            center = ((x1 + x2) / 2.0, (y1 + y2) / 2.0)
        if center is None:
            return
        box = clamp_square_box(
            center[0],
            center[1],
            self.size_spin.value(),
            self._image.width,
            self._image.height,
        )
        self._set_crop_box(box)

    def _set_crop_box(self, box) -> None:
        self._crop_box = box
        self._clear_error()
        self.image_label.set_crop_box(box)
        self._update_preview()

    def _update_preview(self) -> None:
        if self._image is None or self._crop_box is None:
            self.crop_preview.setPixmap(QPixmap())
            self.crop_preview.setText("预览")
            self.warning_label.setText("")
            self._update_path_label()
            return
        crop = crop_square(self._image, self._crop_box)
        preview = crop.resize((84, 84), Image.Resampling.LANCZOS)
        qimg = QImage(
            preview.tobytes(),
            preview.width,
            preview.height,
            preview.width * 3,
            QImage.Format.Format_RGB888,
        ).copy()
        self.crop_preview.setPixmap(QPixmap.fromImage(qimg))
        self.crop_preview.setText("")
        saturation = mean_saturation(crop)
        if saturation < 40.0:
            self.warning_label.setText(
                "提示：当前裁剪区域颜色偏灰，可能选到了已选中/变灰状态的英雄，请确认。"
            )
        else:
            self.warning_label.setText("")
        self._update_path_label()

    def _update_path_label(self, *_args) -> None:
        name = self.name_edit.text().strip()
        if name:
            self.path_label.setText(f"将保存为 assets/hero_{name}.png")
        elif self._crop_box is not None:
            self.path_label.setText("请在右上角输入英雄名")
        else:
            self.path_label.setText("请先在截图上点击新英雄头像")

    def _on_save(self) -> None:
        if self._image is None:
            self._set_error("请先截图或选择一张英雄列表截图。")
            return
        if self._crop_box is None:
            self._set_error("请在截图上点击新英雄的方形头像。")
            return
        name = self.name_edit.text().strip()
        if not name:
            self._set_error("请输入英雄名，名称要与游戏内一致。")
            self.name_edit.setFocus()
            return

        overwrite = False
        if hero_exists(name, self.project_root):
            if self._pending_overwrite_name != name:
                self._pending_overwrite_name = name
                self.btn_save.setText("确认覆盖并保存")
                self._set_error(
                    f"英雄“{name}”已经存在。再次点击“确认覆盖并保存”将替换原头像卡片。",
                    kind="warning",
                )
                return
            overwrite = True

        try:
            crop = crop_square(self._image, self._crop_box)
            result = save_hero_card(
                name,
                crop,
                project_root=self.project_root,
                overwrite=overwrite,
                source=self._source or "gui",
            )
        except DuplicateHeroError as exc:
            self._reset_overwrite_confirmation()
            self._set_error(str(exc))
            return
        except (HeroLibraryError, OSError) as exc:
            self._reset_overwrite_confirmation()
            self._set_error(f"保存失败：{exc}")
            return
        self._clear_error()
        self.added_name = result["name"]
        self.saved_warning = result.get("warning", "")
        self.accept()


class MainWindow(QMainWindow):
    def __init__(self, auto_check_adb: bool = True, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("mainWindow")
        self.setWindowTitle("autowzry · 王者荣耀刷熟练度")
        self.setWindowIcon(load_app_icon())
        self.resize(1180, 800)
        self.setMinimumSize(980, 680)

        self.project_root = get_project_root()
        self.runtime = load_runtime_paths(self.project_root, save=True)
        self.heroes = load_heroes(self.project_root)

        self._log_lines: Deque[Tuple[bool, str]] = deque(maxlen=2000)
        self._state = RunState()
        self._parser = LogParser()
        self._running_mode: Optional[str] = None
        self._session_start_mono: Optional[float] = None
        self._session_frozen: Optional[float] = None
        self._session_start_wall: Optional[float] = None
        self._close_when_finished = False
        self._stop_after_requested = False
        self._loading_config = True
        self._hero_validation_error = ""
        self._backup_validation_error = ""
        self._stats: Dict[str, object] = {}
        self._stats_mtime = 0.0
        self._adb_worker: Optional[AdbWorker] = None
        self._adb_manual = False
        self._adb_action_serial = ""
        self._emulator_connected: Optional[bool] = None
        self._emulator_state = "checking"
        self._auto_connect_paused = False
        self._screencap_worker: Optional[ScreencapWorker] = None

        self._build_ui()
        self._connect_signals()
        self._load_config_into_ui()
        self._init_runner()
        self._init_timers()
        self._set_running_ui(False)
        self._apply_state_to_ui(self._state)

        if auto_check_adb:
            # 界面先显示出来，再在后台自动尝试连接/检测模拟器
            self._refresh_emulator(do_connect=True, manual=False)
        else:
            self._set_emulator_state("disconnected")

    # ------------------------------------------------------------------ UI
    def _build_ui(self) -> None:
        central = QWidget()
        central.setObjectName("root")
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(16, 14, 16, 10)
        main_layout.setSpacing(12)

        # 顶部栏
        header = QFrame()
        header.setObjectName("headerBar")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(16, 10, 16, 10)
        title_box = QVBoxLayout()
        title_box.setSpacing(0)
        title = QLabel("autowzry")
        title.setObjectName("appTitle")
        subtitle = QLabel("王者荣耀刷熟练度 · 可视化启动器")
        subtitle.setObjectName("appSubtitle")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        header_layout.addLayout(title_box)
        header_layout.addStretch(1)
        self.btn_device_chip = QPushButton("● 检测中…  ▾")
        self.btn_device_chip.setObjectName("deviceChip")
        self.btn_device_chip.setMinimumHeight(34)
        self.btn_device_chip.setMinimumWidth(220)
        self.btn_device_chip.setToolTip("点击展开模拟器连接设置")
        self.btn_device_chip.setCursor(Qt.CursorShape.PointingHandCursor)
        header_layout.addWidget(self.btn_device_chip)
        self.btn_connect = QPushButton("连接模拟器")
        self.btn_connect.setObjectName("connectAction")
        self.btn_connect.setMinimumHeight(34)
        self.btn_connect.setMinimumWidth(112)
        self.btn_connect.setCursor(Qt.CursorShape.PointingHandCursor)
        header_layout.addSpacing(8)
        header_layout.addWidget(self.btn_connect)
        main_layout.addWidget(header)

        # 模拟器设备面板（默认折叠，点击右上角设备胶囊后展开）
        self.device_panel = QFrame(central)
        self.device_panel.setObjectName("devicePanel")
        self.device_panel.setFixedWidth(440)
        shadow = QGraphicsDropShadowEffect(self.device_panel)
        shadow.setBlurRadius(28)
        shadow.setOffset(0, 8)
        shadow.setColor(QColor(0, 0, 0, 160))
        self.device_panel.setGraphicsEffect(shadow)
        device_panel_layout = QVBoxLayout(self.device_panel)
        device_panel_layout.setContentsMargins(14, 12, 14, 12)
        device_panel_layout.setSpacing(10)
        device_header = QHBoxLayout()
        device_header.setSpacing(8)
        device_title = QLabel("模拟器连接")
        device_title.setObjectName("sectionTitle")
        device_header.addWidget(device_title)
        self.emulator_chip = QLabel("● 检测中…")
        self.emulator_chip.setMinimumHeight(26)
        self.emulator_chip.setStyleSheet(
            "color: #fbbf24; background: #2b2213; border: 1px solid #6b5226;"
            "border-radius: 12px; padding: 4px 10px; font-weight: 600;"
        )
        device_header.addWidget(self.emulator_chip)
        device_header.addStretch(1)
        self.btn_close_device_panel = QPushButton("✕")
        self.btn_close_device_panel.setObjectName("panelClose")
        self.btn_close_device_panel.setFixedSize(28, 28)
        self.btn_close_device_panel.setToolTip("收起模拟器连接面板")
        device_header.addWidget(self.btn_close_device_panel)
        device_panel_layout.addLayout(device_header)

        device_row = QHBoxLayout()
        device_row.setSpacing(8)
        self.device_combo = StyledComboBox()
        self.device_combo.setEditable(True)
        self.device_combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.device_combo.setMaxVisibleItems(8)
        self.device_combo.setMinimumWidth(220)
        self.device_combo.setEditText(self.runtime.get("adb_serial", "127.0.0.1:5555"))
        self.device_combo.setToolTip(
            "选择或输入模拟器 ADB 地址（如 127.0.0.1:5555）；多开时会列出所有已连接设备"
        )
        if self.device_combo.lineEdit() is not None:
            self.device_combo.lineEdit().setPlaceholderText("127.0.0.1:5555")
        self.btn_refresh_devices = QPushButton("刷新")
        self.btn_refresh_devices.setMinimumHeight(34)
        self.btn_refresh_devices.setFixedWidth(58)
        self.btn_refresh_devices.setToolTip("刷新 adb devices 列表")
        device_row.addWidget(self.device_combo, 1)
        device_row.addWidget(self.btn_refresh_devices)
        device_panel_layout.addLayout(device_row)

        self.btn_preview = QPushButton("画面预览")
        self.btn_preview.setMinimumHeight(34)
        self.btn_preview.setMinimumWidth(96)
        self.btn_preview.setToolTip("截取当前模拟器的画面，多开时确认是否连到正确的模拟器")
        device_footer = QHBoxLayout()
        device_footer.setSpacing(10)
        device_hint = QLabel("多开模拟器时，请先在上方选择设备，再点“画面预览”确认画面是否正确。")
        device_hint.setObjectName("panelHint")
        device_hint.setWordWrap(True)
        device_footer.addWidget(device_hint, 1)
        device_footer.addWidget(self.btn_preview)
        device_panel_layout.addLayout(device_footer)
        self.device_panel.setVisible(False)

        # 状态卡片
        cards_grid = QGridLayout()
        cards_grid.setHorizontalSpacing(12)
        cards_grid.setVerticalSpacing(12)
        self.card_game = StatusCard("当前局数", "未开始")
        self.card_phase = StatusCard("当前阶段", "未运行")
        self.card_session = StatusCard("本次启动已运行", "--:--")
        self.card_game_time = StatusCard("本局已用时", "--:--")
        self.card_done = StatusCard("已打局数", "0 局")
        self.card_avg = StatusCard("平均每局", "--")
        cards = [
            self.card_game,
            self.card_phase,
            self.card_session,
            self.card_game_time,
            self.card_done,
            self.card_avg,
        ]
        for i, card in enumerate(cards):
            cards_grid.addWidget(card, i // 3, i % 3)
        main_layout.addLayout(cards_grid)

        # 配置区
        config_box = SectionCard("配置", "修改后下一局生效")
        config_layout = config_box.content_layout
        config_row = QHBoxLayout()
        config_row.setSpacing(20)

        hero_field = QVBoxLayout()
        hero_field.setSpacing(6)
        hero_label = QLabel("目标英雄")
        hero_label.setObjectName("fieldLabel")
        hero_field.addWidget(hero_label)

        self.hero_combo = StyledComboBox()
        self.hero_combo.setEditable(True)
        self.hero_combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.hero_combo.setMaxVisibleItems(5)
        self.hero_combo.addItems(self.heroes)
        self.hero_combo.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.hero_combo.setMinimumWidth(200)
        self.hero_combo.setToolTip("从卡片库选择英雄，或直接输入英雄名搜索")
        if self.hero_combo.lineEdit() is not None:
            self.hero_combo.lineEdit().setPlaceholderText("输入英雄名搜索（如：云缨）")
            palette = self.hero_combo.lineEdit().palette()
            palette.setColor(QPalette.ColorRole.PlaceholderText, QColor("#74899e"))
            self.hero_combo.lineEdit().setPalette(palette)
        self._hero_search_model, self._hero_completer = (
            self._attach_filtered_completer(
                self.hero_combo,
                list(self.heroes),
                self._on_hero_completion_activated,
            )
        )
        if self.hero_combo.lineEdit() is not None:
            self.hero_combo.lineEdit().textEdited.connect(
                self._on_hero_search_edited
            )
            self.hero_combo.lineEdit().installEventFilter(self)
        hero_field.addWidget(self.hero_combo)

        difficulty_field = QVBoxLayout()
        difficulty_field.setSpacing(6)
        difficulty_label = QLabel("人机难度")
        difficulty_label.setObjectName("fieldLabel")
        difficulty_field.addWidget(difficulty_label)

        self.difficulty_combo = StyledComboBox()
        for num, name in DIFFICULTY_OPTIONS:
            self.difficulty_combo.addItem(name, num)
        self.difficulty_combo.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.difficulty_combo.setMinimumWidth(200)
        self.difficulty_combo.setToolTip(
            "倔强青铜（默认，最快） / 荣耀黄金 / 永恒钻石 / 至尊星耀 / 最终试炼"
        )
        difficulty_field.addWidget(self.difficulty_combo)

        config_row.addLayout(difficulty_field, 1)
        config_row.addLayout(hero_field, 1)

        self.hero_preview = QLabel("无卡片")
        self.hero_preview.setObjectName("heroPreview")
        self.hero_preview.setFixedSize(68, 68)
        self.hero_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        config_row.addWidget(
            self.hero_preview, 0, Qt.AlignmentFlag.AlignVCenter
        )
        config_layout.addLayout(config_row)

        save_row = QHBoxLayout()
        save_row.setSpacing(12)
        self.btn_save_config = QPushButton("保存配置")
        self.btn_save_config.setObjectName("tonal")
        self.btn_save_config.setToolTip("写入 configs/WZRY.0.运行模式.txt，下一局循环生效")
        self.btn_add_hero = QPushButton("＋ 添加英雄")
        self.btn_add_hero.setToolTip("从截图裁剪新英雄头像并加入英雄卡片库")
        self.btn_fallback_settings = QPushButton(f"备用英雄 · {BACKUP_NONE_LABEL}")
        self.btn_fallback_settings.setObjectName("tonal")
        self.btn_fallback_settings.setToolTip(
            "配置目标英雄未能选中时启用的备用英雄（正常对局不会切换）"
        )
        self.config_status = QLabel("已加载当前配置")
        self.config_status.setObjectName("configStatus")
        self.chk_close_game = QCheckBox("停止后关闭游戏")
        self.chk_close_game.setToolTip(
            "未勾选：打完本局后只退出脚本，保留王者荣耀当前画面\n"
            "勾选：退出脚本时同时关闭游戏并断开设备"
        )
        save_row.addWidget(self.btn_fallback_settings)
        save_row.addWidget(self.btn_add_hero)
        save_row.addWidget(self.chk_close_game)
        save_row.addStretch(1)
        save_row.addWidget(self.config_status)
        save_row.addWidget(self.btn_save_config)
        config_layout.addLayout(save_row)
        main_layout.addWidget(config_box)

        # 失败备用英雄折叠面板（低频容错设置，不长期占用主配置行）
        self.fallback_panel = QFrame(central)
        self.fallback_panel.setObjectName("fallbackPanel")
        self.fallback_panel.setFixedWidth(410)
        fallback_shadow = QGraphicsDropShadowEffect(self.fallback_panel)
        fallback_shadow.setBlurRadius(28)
        fallback_shadow.setOffset(0, 8)
        fallback_shadow.setColor(QColor(0, 0, 0, 160))
        self.fallback_panel.setGraphicsEffect(fallback_shadow)
        fallback_layout = QVBoxLayout(self.fallback_panel)
        fallback_layout.setContentsMargins(14, 12, 14, 12)
        fallback_layout.setSpacing(10)
        fallback_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        fallback_header = QHBoxLayout()
        fallback_header.setSpacing(8)
        fallback_title = QLabel("目标失败时的备用英雄")
        fallback_title.setObjectName("sectionTitle")
        fallback_header.addWidget(fallback_title)
        fallback_header.addStretch(1)
        self.btn_close_fallback_panel = QPushButton("✕")
        self.btn_close_fallback_panel.setObjectName("panelClose")
        self.btn_close_fallback_panel.setFixedSize(28, 28)
        self.btn_close_fallback_panel.setToolTip("收起备用英雄设置")
        fallback_header.addWidget(self.btn_close_fallback_panel)
        fallback_layout.addLayout(fallback_header)

        self.fallback_hint = QLabel()
        self.fallback_hint.setObjectName("panelDescription")
        self.fallback_hint.setWordWrap(True)
        fallback_layout.addWidget(self.fallback_hint)

        self.backup_combo = StyledComboBox()
        self.backup_combo.setEditable(True)
        self.backup_combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.backup_combo.setMaxVisibleItems(5)
        self.backup_combo.addItems([BACKUP_NONE_LABEL] + list(self.heroes))
        self.backup_combo.setMinimumHeight(36)
        self.backup_combo.setToolTip(
            "可选。仅目标英雄未能选中时尝试；正常对局不会切换。"
        )
        if self.backup_combo.lineEdit() is not None:
            self.backup_combo.lineEdit().setPlaceholderText("搜索备用英雄，或选择“不设置”")
            palette = self.backup_combo.lineEdit().palette()
            palette.setColor(QPalette.ColorRole.PlaceholderText, QColor("#74899e"))
            self.backup_combo.lineEdit().setPalette(palette)
        self._backup_search_model, self._backup_completer = (
            self._attach_filtered_completer(
                self.backup_combo,
                [BACKUP_NONE_LABEL] + list(self.heroes),
                self._on_backup_completion_activated,
            )
        )
        if self.backup_combo.lineEdit() is not None:
            self.backup_combo.lineEdit().textEdited.connect(
                self._on_backup_search_edited
            )
            self.backup_combo.lineEdit().installEventFilter(self)
        fallback_layout.addWidget(self.backup_combo)

        self.fallback_error = QLabel("")
        self.fallback_error.setObjectName("validationError")
        self.fallback_error.setWordWrap(True)
        self.fallback_error.setMinimumHeight(17)
        self.fallback_error.hide()
        fallback_layout.addWidget(self.fallback_error)

        fallback_note = QLabel("修改后点击“保存配置”，下一局生效。")
        fallback_note.setObjectName("panelHint")
        fallback_layout.addWidget(fallback_note)
        self.fallback_panel.setVisible(False)

        # 控制按钮
        controls = QHBoxLayout()
        controls.setSpacing(10)
        self.btn_main = QPushButton("▶ 开始循环")
        self.btn_main.setObjectName("primary")
        self.btn_main.setToolTip("启动 python wzry.py configs/config.win.yaml，循环刷熟练度")
        self.btn_single = QPushButton("▶ 只跑一局")
        self.btn_single.setObjectName("tonal")
        self.btn_single.setToolTip("启动 python tools/run_one_match.py，只打一局")
        self.btn_force_stop = QPushButton("✕ 强制停止")
        self.btn_force_stop.setObjectName("danger")
        self.btn_force_stop.setToolTip("立即终止本 GUI 启动的脚本并清理 ADB 端口转发")
        for btn in (self.btn_main, self.btn_single, self.btn_force_stop):
            btn.setMinimumHeight(42)
            btn.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        controls.addWidget(self.btn_main, 2)
        controls.addWidget(self.btn_single, 1)
        controls.addWidget(self.btn_force_stop, 1)
        main_layout.addLayout(controls)

        # 日志区
        log_box = SectionCard("实时日志", "最近 2000 行 · 支持关键行过滤")
        log_layout = log_box.content_layout
        log_layout.setSpacing(8)
        log_bar = QHBoxLayout()
        self.chk_key_only = QCheckBox("只看关键行")
        self.chk_key_only.setToolTip("隐藏大量寻找/匹配过程日志，只显示局数、选英雄、对局、结算等关键行")
        self.chk_autoscroll = QCheckBox("自动滚动")
        self.chk_autoscroll.setChecked(True)
        self.chk_autoscroll.setToolTip("日志更新时自动滚到最底部")
        self.btn_open_log = QPushButton("打开日志文件")
        self.btn_open_log.setMinimumHeight(30)
        log_bar.addWidget(self.chk_key_only)
        log_bar.addWidget(self.chk_autoscroll)
        log_bar.addStretch(1)
        log_bar.addWidget(self.btn_open_log)
        log_layout.addLayout(log_bar)

        self.log_view = QPlainTextEdit()
        self.log_view.setObjectName("logView")
        self.log_view.setReadOnly(True)
        self.log_view.setMaximumBlockCount(2000)
        # 长 Traceback/命令参数较多时在框内自动折行，不产生底部横向滚动条。
        self.log_view.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        self.log_view.setWordWrapMode(QTextOption.WrapMode.WrapAnywhere)
        self.log_view.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.log_view.setPlaceholderText(
            "点击“开始循环”或“只跑一局”后，这里会实时显示脚本日志…"
        )
        mono = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
        mono.setPointSize(9)
        self.log_view.setFont(mono)
        self.highlighter = LogHighlighter(self.log_view.document())
        log_layout.addWidget(self.log_view, 1)
        main_layout.addWidget(log_box, 1)

        self._build_toast(central)
        self.setStatusBar(QStatusBar(self))
        self.statusBar().hide()
        self._update_runtime_tooltip()

    def _build_toast(self, parent: QWidget) -> None:
        """创建不占布局、不阻塞操作的轻量提示条。"""
        self.toast_label = QLabel(parent)
        self.toast_label.setObjectName("toastBanner")
        self.toast_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.toast_label.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents, True
        )
        self.toast_label.hide()
        self.toast_timer = QTimer(self)
        self.toast_timer.setSingleShot(True)
        self.toast_timer.timeout.connect(self.toast_label.hide)

    def _attach_filtered_completer(
        self,
        combo: QComboBox,
        items: List[str],
        activated_slot,
    ) -> Tuple[QStringListModel, QCompleter]:
        """给可编辑下拉框安装独立的动态补全模型，避免默认模型只能做死板前缀匹配。"""
        model = QStringListModel(items, self)
        completer = QCompleter(model, combo)
        completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        # 候选列表已经由 search_hero_names 过滤，所以补全器本身只显示模型中的全部结果。
        completer.setFilterMode(Qt.MatchFlag.MatchStartsWith)
        completer.setCompletionPrefix("")
        popup = completer.popup()
        if popup is not None:
            popup.setObjectName("comboPopupList")
            popup.setUniformItemSizes(True)
            popup.setTextElideMode(Qt.TextElideMode.ElideRight)
            popup.setItemDelegate(ComboItemDelegate(popup))
            popup.installEventFilter(self)
        combo.setCompleter(completer)
        completer.activated[str].connect(activated_slot)
        return model, completer

    def _update_filtered_completions(
        self,
        combo: QComboBox,
        model: QStringListModel,
        completer: QCompleter,
        query: str,
        pool: List[str],
    ) -> None:
        """根据输入关键字即时更新候选；只展示候选，不改写输入框中的任何文字。"""
        query = (query or "").strip()
        popup = completer.popup()
        matches = search_hero_names(query, pool) if query else list(pool)
        model.setStringList(matches)
        completer.setCompletionPrefix("")
        if popup is not None:
            popup.hide()
        if not matches:
            return
        completer.complete()
        if popup is not None:
            # 只展示候选，不预设/高亮第一项。中文输入法按回车提交拼音时，
            # 若候选被预选，Qt 会把“上官”误替换成“上官婉儿”。
            popup.clearSelection()
            popup.setCurrentIndex(QModelIndex())
            QTimer.singleShot(
                0,
                lambda c=combo, cp=completer: self._place_completer_popup(c, cp),
            )

    def _place_completer_popup(self, combo: QComboBox, completer: QCompleter) -> None:
        """候选弹窗与下拉框等宽、间隔 6px，并限制为 5 行，避免紧贴或过长。"""
        popup = completer.popup()
        if popup is None or not popup.isVisible():
            return
        popup.clearSelection()
        popup.setCurrentIndex(QModelIndex())
        anchor = combo.rect().translated(combo.mapToGlobal(QPoint(0, 0)))
        width = max(180, combo.width())
        completion_model = completer.completionModel()
        visible_rows = max(1, min(5, completion_model.rowCount()))
        row_height = popup.sizeHintForRow(0) if popup.model() is not None else 34
        row_height = max(34, int(row_height))
        # sizeHintForRow 已包含列表项自身的上下 margin；外框只额外保留 1px 边框。
        height = row_height * visible_rows + popup.frameWidth() * 2
        gap = 6
        if (
            combo is self.backup_combo
            and getattr(self, "fallback_panel", None) is not None
            and self.fallback_panel.isVisible()
        ):
            # 先把备用面板扩展到能完整容纳候选框，再按面板内输入框的新位置放置候选框。
            self._fit_fallback_panel_to_popup(height)
            anchor = combo.rect().translated(combo.mapToGlobal(QPoint(0, 0)))
            popup.setGeometry(
                anchor.left(),
                anchor.bottom() + 1 + gap,
                width,
                height,
            )
            return
        x = anchor.left()
        y = anchor.bottom() + 1 + gap
        screen = combo.screen().availableGeometry() if combo.screen() is not None else None
        if screen is not None:
            if y + height > screen.bottom() + 1:
                y = anchor.top() - height - gap
            x = max(screen.left(), min(x, screen.right() - width + 1))
            y = max(screen.top(), min(y, screen.bottom() - height + 1))
        popup.setGeometry(x, y, width, height)

    def _on_hero_search_edited(self, text: str) -> None:
        self._update_filtered_completions(
            self.hero_combo,
            self._hero_search_model,
            self._hero_completer,
            text,
            list(self.heroes),
        )

    def _on_hero_completion_activated(self, text: str) -> None:
        self._hero_completer.setCompletionPrefix("")
        self.hero_combo.setEditText(text)

    def _reopen_hero_completions(self) -> None:
        self._update_filtered_completions(
            self.hero_combo,
            self._hero_search_model,
            self._hero_completer,
            self.hero_combo.currentText(),
            list(self.heroes),
        )

    def _on_backup_search_edited(self, text: str) -> None:
        self._update_filtered_completions(
            self.backup_combo,
            self._backup_search_model,
            self._backup_completer,
            text,
            [BACKUP_NONE_LABEL] + list(self.heroes),
        )

    def _on_backup_completion_activated(self, text: str) -> None:
        self._backup_completer.setCompletionPrefix("")
        self.backup_combo.setEditText(text)

    def _reopen_backup_completions(self) -> None:
        self._update_filtered_completions(
            self.backup_combo,
            self._backup_search_model,
            self._backup_completer,
            self.backup_combo.currentText(),
            [BACKUP_NONE_LABEL] + list(self.heroes),
        )

    def _position_toast(self) -> None:
        toast = getattr(self, "toast_label", None)
        central = self.centralWidget()
        if toast is None or central is None or toast.isHidden():
            return
        toast.adjustSize()
        x = max(16, (central.width() - toast.width()) // 2)
        y = max(16, central.height() - toast.height() - 28)
        toast.move(x, y)

    def _show_toast(self, text: str, kind: str = "info", timeout: int = 4200) -> None:
        toast = getattr(self, "toast_label", None)
        if toast is None:
            return
        toast.setProperty("kind", kind)
        toast.style().unpolish(toast)
        toast.style().polish(toast)
        toast.setText(text)
        toast.adjustSize()
        self._position_toast()
        toast.show()
        toast.raise_()
        QTimer.singleShot(0, self._position_toast)
        self.toast_timer.start(max(800, int(timeout)))

    def _connect_signals(self) -> None:
        self.btn_device_chip.clicked.connect(self._toggle_device_panel)
        self.btn_close_device_panel.clicked.connect(self._hide_device_panel)
        self.btn_connect.clicked.connect(self._on_connect_clicked)
        self.btn_refresh_devices.clicked.connect(self._refresh_device_list)
        self.btn_preview.clicked.connect(self._on_preview_clicked)
        self.device_combo.activated.connect(self._on_device_activated)
        if self.device_combo.lineEdit() is not None:
            self.device_combo.lineEdit().editingFinished.connect(self._on_device_edited)
        self.btn_save_config.clicked.connect(lambda: self._save_config(False))
        self.btn_add_hero.clicked.connect(self._on_add_hero_clicked)
        self.btn_main.clicked.connect(self._on_main_clicked)
        self.btn_single.clicked.connect(lambda: self._start("single"))
        self.btn_force_stop.clicked.connect(self._on_force_stop)
        self.btn_open_log.clicked.connect(self._on_open_log)
        self.btn_fallback_settings.clicked.connect(self._toggle_fallback_panel)
        self.btn_close_fallback_panel.clicked.connect(self._hide_fallback_panel)
        self.hero_combo.currentTextChanged.connect(self._on_hero_changed)
        self.backup_combo.currentTextChanged.connect(self._on_backup_changed)
        self.difficulty_combo.currentIndexChanged.connect(self._on_config_changed)
        self.chk_close_game.toggled.connect(self._on_config_changed)
        self.chk_key_only.toggled.connect(self._on_key_only_toggled)

    def _update_runtime_tooltip(self) -> None:
        tip = (
            f"自动化 Python: {self.runtime.get('python_exe')}\n"
            f"ADB: {self.runtime.get('adb_exe')}\n"
            f"设备: {self.runtime.get('adb_serial')}"
        )
        self.emulator_chip.setToolTip(tip)
        self.btn_device_chip.setToolTip(
            "点击展开模拟器连接设置\n" + tip
        )
        self.device_combo.setToolTip(
            "选择或输入模拟器 ADB 地址（如 127.0.0.1:5555）；多开时会列出所有已连接设备\n"
            + tip
        )

    # ---------------------------------------------------------------- config
    def _load_config_into_ui(self) -> None:
        self._loading_config = True
        settings = read_run_mode(self.project_root)
        hero = settings.get("hero") or DEFAULT_HERO
        if self.hero_combo.findText(hero) < 0:
            self.hero_combo.addItem(hero)
        self.hero_combo.setCurrentText(hero)
        backup = str(settings.get("backup_hero") or "").strip()
        if backup and self.backup_combo.findText(backup) < 0:
            self.backup_combo.addItem(backup)
        self.backup_combo.setCurrentText(backup or BACKUP_NONE_LABEL)
        idx = self.difficulty_combo.findData(int(settings.get("difficulty", 1)))
        if idx >= 0:
            self.difficulty_combo.setCurrentIndex(idx)
        self.chk_close_game.setChecked(
            bool(settings.get("close_game_on_stop", False))
        )
        self._update_hero_preview()
        self._loading_config = False
        self._validate_config_fields(update_status=False)
        if self._hero_validation_error or self._backup_validation_error:
            self._refresh_validation_summary()
        else:
            self.config_status.setStyleSheet("color: #8ea1b6;")
            self.config_status.setText("已加载当前配置")

    def _current_difficulty(self) -> int:
        value = self.difficulty_combo.currentData()
        try:
            return int(value)
        except Exception:
            return 1

    def _selected_backup_hero(self) -> str:
        text = self.backup_combo.currentText().strip()
        if not text or text == BACKUP_NONE_LABEL:
            return ""
        return text

    def _set_control_invalid(self, control: QWidget, invalid: bool) -> None:
        control.setProperty("invalid", "true" if invalid else "false")
        self._repolish(control)

    def _show_config_error(self, message: str, detail: str = "") -> None:
        self.config_status.setToolTip(detail or message)
        self.config_status.setStyleSheet("color: #f87171;")
        self.config_status.setText(message)

    def _validation_error_for_hero(self, name: str, label: str, allow_empty: bool = False) -> str:
        if not name:
            return "" if allow_empty else f"{label}不能为空，请从候选中选择。"
        if name not in self.heroes:
            return f"{label}“{name}”不存在，请从候选中选择。"
        if hero_card_path(name, self.project_root) is None:
            return f"{label}“{name}”缺少卡片文件。"
        return ""

    def _validate_config_fields(self, update_status: bool = True) -> bool:
        hero = self.hero_combo.currentText().strip()
        backup = self._selected_backup_hero()
        hero_error = self._validation_error_for_hero(hero, "目标英雄")
        backup_error = self._validation_error_for_hero(
            backup, "备用英雄", allow_empty=True
        )
        if backup and backup == hero:
            backup_error = "备用英雄不能与目标英雄相同。"
        self._hero_validation_error = hero_error
        self._backup_validation_error = backup_error

        self._set_control_invalid(self.hero_combo, bool(hero_error))
        self._set_control_invalid(self.backup_combo, bool(backup_error))
        self.fallback_error.setText(backup_error)
        self.fallback_error.setVisible(bool(backup_error))
        self._update_backup_button()
        if self.fallback_panel.isVisible():
            popup = (
                self._backup_completer.popup()
                if hasattr(self, "_backup_completer")
                else None
            )
            if popup is not None and popup.isVisible():
                self._fit_fallback_panel_to_popup(popup.height())
            else:
                self._position_fallback_panel()

        valid = not hero_error and not backup_error
        if update_status:
            self._refresh_validation_summary()
        return valid

    def _refresh_validation_summary(self) -> None:
        if self._hero_validation_error and self._backup_validation_error:
            self._show_config_error(
                "目标英雄和备用英雄均无效",
                f"{self._hero_validation_error}\n{self._backup_validation_error}",
            )
        elif self._hero_validation_error:
            self._show_config_error(
                "目标英雄未选择有效英雄",
                self._hero_validation_error,
            )
        elif self._backup_validation_error:
            self._show_config_error(
                "备用英雄未选择有效英雄",
                self._backup_validation_error,
            )
        elif not self._loading_config:
            self._mark_config_dirty()

    def _update_backup_button(self) -> None:
        selected = self._selected_backup_hero()
        if selected:
            invalid_suffix = "（无效）" if self._backup_validation_error else ""
            self.btn_fallback_settings.setText(
                f"备用英雄 · {selected}{invalid_suffix}"
            )
            hint = (
                f"仅当目标英雄未能选中时尝试“{selected}”；"
                "正常对局不会切换英雄。"
            )
        else:
            self.btn_fallback_settings.setText(f"备用英雄 · {BACKUP_NONE_LABEL}")
            hint = (
                "仅当目标英雄未能选中时启用；当前未设置，"
                "选择失败时会使用原坐标网格应急兜底。"
            )
        self.fallback_hint.setText(hint)

    def _on_backup_changed(self, _text: str = "") -> None:
        if not self._loading_config:
            self._validate_config_fields(update_status=True)

    def _difficulty_label(self, n: int) -> str:
        return difficulty_name(int(n)) or str(int(n))

    def _update_hero_preview(self) -> None:
        hero = self.hero_combo.currentText().strip()
        path = hero_card_path(hero, self.project_root) if hero else None
        if path is None:
            self.hero_preview.setPixmap(QPixmap())
            self.hero_preview.setText("无卡片")
            return
        pix = QPixmap(str(path))
        if pix.isNull():
            self.hero_preview.setPixmap(QPixmap())
            self.hero_preview.setText("无卡片")
            return
        size = self.hero_preview.width()
        scaled = pix.scaled(
            size,
            size,
            Qt.AspectRatioMode.KeepAspectRatioByExpanding,
            Qt.TransformationMode.SmoothTransformation,
        )
        x = max(0, (scaled.width() - size) // 2)
        y = max(0, (scaled.height() - size) // 2)
        cropped = scaled.copy(x, y, size, size)
        canvas = QPixmap(size, size)
        canvas.fill(Qt.GlobalColor.transparent)
        painter = QPainter(canvas)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(0.5, 0.5, size - 1, size - 1)
        clip_path = QPainterPath()
        clip_path.addRoundedRect(rect, 10, 10)
        painter.setClipPath(clip_path)
        painter.drawPixmap(0, 0, cropped)
        painter.setClipping(False)
        painter.setPen(QPen(QColor("#2b4358"), 1))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(rect, 10, 10)
        painter.end()
        self.hero_preview.setText("")
        self.hero_preview.setPixmap(canvas)

    def _on_hero_changed(self, _text: str) -> None:
        self._update_hero_preview()
        if not self._loading_config:
            self._validate_config_fields(update_status=True)

    def _on_config_changed(self, _value: object = None) -> None:
        if not self._loading_config:
            self._mark_config_dirty()

    def _mark_config_dirty(self) -> None:
        self.config_status.setToolTip("")
        self.config_status.setStyleSheet("color: #fbbf24;")
        self.config_status.setText("有未保存修改（下一局生效）")

    def _save_config(self, silent: bool) -> bool:
        if not self._validate_config_fields(update_status=False):
            if self._backup_validation_error:
                self._show_fallback_panel()
                self._position_fallback_panel()
            self._refresh_validation_summary()
            return False
        hero = self.hero_combo.currentText().strip()
        backup_hero = self._selected_backup_hero()
        difficulty = self._current_difficulty()
        try:
            write_run_mode(
                hero,
                difficulty,
                self.project_root,
                backup_hero=backup_hero,
                close_game_on_stop=self.chk_close_game.isChecked(),
            )
        except Exception as exc:
            self._show_config_error(
                "保存配置失败，请检查文件权限",
                str(exc),
            )
            return False
        self._validate_config_fields(update_status=False)
        self.config_status.setToolTip("")
        self.config_status.setStyleSheet("color: #4ade80;")
        self.config_status.setText("已保存（下一局生效）")
        if not silent:
            self.statusBar().showMessage("配置已保存，下一局循环生效", 4000)
        return True

    def _on_add_hero_clicked(self) -> None:
        self._hide_device_panel()
        self._hide_fallback_panel()
        image_bytes = None
        source = ""
        if self._emulator_connected:
            serial = self._current_serial()
            if self.runtime.get("adb_exe") and serial:
                QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
                try:
                    ok, data, _err = adb_screencap(self.runtime["adb_exe"], serial)
                finally:
                    QApplication.restoreOverrideCursor()
                if ok:
                    image_bytes = data
                    source = f"模拟器 {serial}"
        dialog = AddHeroDialog(
            self.project_root,
            initial_image_bytes=image_bytes,
            source_label=source,
            adb_exe=self.runtime.get("adb_exe", ""),
            serial=self._current_serial(),
            parent=self,
        )
        if dialog.exec() == QDialog.DialogCode.Accepted and dialog.added_name:
            self._reload_hero_library(dialog.added_name, dialog.saved_warning)

    def _reload_hero_library(self, select_name: str = "", warning: str = "") -> None:
        previous = self.hero_combo.currentText().strip()
        previous_backup = self._selected_backup_hero()
        self.heroes = load_heroes(self.project_root)
        self._loading_config = True
        self.hero_combo.blockSignals(True)
        self.backup_combo.blockSignals(True)
        self.hero_combo.clear()
        self.hero_combo.addItems(self.heroes)
        self.backup_combo.clear()
        self.backup_combo.addItems([BACKUP_NONE_LABEL] + list(self.heroes))
        self._hero_search_model.setStringList(list(self.heroes))
        self._backup_search_model.setStringList(
            [BACKUP_NONE_LABEL] + list(self.heroes)
        )
        self.hero_combo.blockSignals(False)
        self.backup_combo.blockSignals(False)
        target = ""
        if select_name and select_name in self.heroes:
            target = select_name
        elif previous and previous in self.heroes:
            target = previous
        elif self.heroes:
            target = self.heroes[0]
        if target:
            self.hero_combo.setCurrentText(target)
        backup_target = (
            previous_backup if previous_backup in self.heroes else ""
        )
        self.backup_combo.setCurrentText(backup_target or BACKUP_NONE_LABEL)
        self._loading_config = False
        self._update_hero_preview()
        valid = self._validate_config_fields(update_status=False)
        if not valid:
            self._refresh_validation_summary()
        elif select_name:
            self.config_status.setStyleSheet(
                "color: #86efac; background: #10261c; border: 1px solid #24573f;"
                " border-radius: 10px; padding: 4px 10px;"
            )
            text = f"✓ 已添加英雄：{select_name} · 已选中（待保存配置）"
            if warning:
                text += " · 请确认头像未变灰"
            self.config_status.setText(text)

    # -------------------------------------------------------------- adb state
    def _current_serial(self) -> str:
        text = self.device_combo.currentText().strip()
        return text or str(self.runtime.get("adb_serial") or "127.0.0.1:5555")

    def _apply_serial(self, serial: str) -> None:
        serial = (serial or "").strip()
        if not serial:
            return
        changed = self.runtime.get("adb_serial") != serial
        self.runtime["adb_serial"] = serial
        if changed:
            save_runtime_paths(self.runtime, self.project_root)
        self.device_combo.blockSignals(True)
        self.device_combo.setEditText(serial)
        self.device_combo.blockSignals(False)
        self._update_runtime_tooltip()
        self._update_device_chip()

    def _update_device_combo(self, devices, preferred: str = "") -> None:
        current = self.device_combo.currentText().strip()
        online: List[str] = []
        for serial, state in devices or []:
            if state == "device" and serial not in online:
                online.append(serial)
        target = preferred or current or str(
            self.runtime.get("adb_serial") or "127.0.0.1:5555"
        )
        if target and target not in online:
            online.append(target)
        existing = [
            self.device_combo.itemText(i) for i in range(self.device_combo.count())
        ]
        if online != existing:
            self.device_combo.blockSignals(True)
            self.device_combo.clear()
            self.device_combo.addItems(online)
            self.device_combo.blockSignals(False)
        self.device_combo.blockSignals(True)
        self.device_combo.setEditText(target)
        self.device_combo.blockSignals(False)
        self._update_device_chip()

    def _update_device_chip(self) -> None:
        state_text = {
            "connected": "已连接",
            "disconnected": "未连接",
            "checking": "检测中…",
            "paused": "已断开",
        }.get(self._emulator_state, "未连接")
        arrow = (
            "▴"
            if getattr(self, "device_panel", None) is not None
            and self.device_panel.isVisible()
            else "▾"
        )
        self.btn_device_chip.setText(
            f"● {state_text}  ·  {self._current_serial()}   {arrow}"
        )
        self.btn_device_chip.setProperty("state", self._emulator_state)
        self.btn_device_chip.style().unpolish(self.btn_device_chip)
        self.btn_device_chip.style().polish(self.btn_device_chip)

    def _toggle_device_panel(self) -> None:
        if self.device_panel.isVisible():
            self._hide_device_panel()
        else:
            self._show_device_panel()

    def _position_device_panel(self) -> None:
        central = self.centralWidget()
        if central is None:
            return
        self.device_panel.adjustSize()
        w = self.device_panel.width()
        h = self.device_panel.height()
        anchor = self.btn_device_chip.mapTo(
            central, QPoint(0, self.btn_device_chip.height() + 8)
        )
        x = anchor.x() + self.btn_device_chip.width() - w
        x = max(8, min(x, max(8, central.width() - w - 8)))
        y = max(8, min(anchor.y(), max(8, central.height() - h - 8)))
        self.device_panel.setGeometry(x, y, w, h)

    def _show_device_panel(self) -> None:
        self._hide_fallback_panel()
        self._position_device_panel()
        self.device_panel.show()
        self.device_panel.raise_()
        self._update_device_chip()
        self._update_overlay_event_filter()
        self._refresh_device_list()

    def _hide_device_panel(self) -> None:
        self.device_panel.hide()
        self._update_device_chip()
        self._update_overlay_event_filter()

    def _toggle_fallback_panel(self) -> None:
        if self.fallback_panel.isVisible():
            self._hide_fallback_panel()
        else:
            self._show_fallback_panel()

    def _position_fallback_panel(self, extra_height: int = 0) -> None:
        central = self.centralWidget()
        if central is None:
            return
        w = self.fallback_panel.width()
        base_h = max(
            self.fallback_panel.sizeHint().height(),
            self.fallback_panel.minimumSizeHint().height(),
        )
        h = base_h + max(0, int(extra_height))
        anchor = self.btn_fallback_settings.mapTo(central, QPoint(0, 0))
        x = anchor.x() + self.btn_fallback_settings.width() - w
        x = max(8, min(x, max(8, central.width() - w - 8)))
        above = anchor.y() - h - 8
        below = anchor.y() + self.btn_fallback_settings.height() + 8
        if above >= 8:
            y = above
        else:
            y = min(below, max(8, central.height() - h - 8))
        self.fallback_panel.setGeometry(x, max(8, y), w, h)

    def _fit_fallback_panel_to_popup(self, popup_height: int) -> None:
        """临时扩展备用面板，使候选框完整落在面板边框内部。"""
        if not self.fallback_panel.isVisible():
            return
        combo_bottom = self.backup_combo.mapTo(
            self.fallback_panel, QPoint(0, self.backup_combo.height())
        ).y()
        base_h = max(
            self.fallback_panel.sizeHint().height(),
            self.fallback_panel.minimumSizeHint().height(),
        )
        required_h = combo_bottom + 6 + int(popup_height) + 12
        extra = max(0, required_h - base_h)
        self._position_fallback_panel(extra_height=extra)

    def _restore_fallback_panel_size(self) -> None:
        if not self.fallback_panel.isVisible():
            return
        popup = (
            self._backup_completer.popup()
            if hasattr(self, "_backup_completer")
            else None
        )
        if popup is not None and popup.isVisible():
            return
        self._position_fallback_panel()

    def _show_fallback_panel(self) -> None:
        if self.device_panel.isVisible():
            self._hide_device_panel()
        self._update_backup_button()
        self._position_fallback_panel()
        self.fallback_panel.show()
        self.fallback_panel.raise_()
        self._update_overlay_event_filter()

    def _hide_fallback_panel(self) -> None:
        if hasattr(self, "_backup_completer"):
            popup = self._backup_completer.popup()
            if popup is not None and popup.isVisible():
                popup.hide()
        panel = getattr(self, "fallback_panel", None)
        if panel is not None:
            panel.hide()
        self._update_overlay_event_filter()

    def _update_overlay_event_filter(self) -> None:
        app = QApplication.instance()
        if app is not None:
            device_visible = (
                getattr(self, "device_panel", None) is not None
                and self.device_panel.isVisible()
            )
            fallback_visible = (
                getattr(self, "fallback_panel", None) is not None
                and self.fallback_panel.isVisible()
            )
            if device_visible or fallback_visible:
                app.installEventFilter(self)
            else:
                app.removeEventFilter(self)

    @staticmethod
    def _combo_popup_contains(combo: QComboBox, global_pos: QPoint) -> bool:
        try:
            view = combo.view()
            popup = view.window() if view is not None else None
            return bool(
                popup is not None
                and popup.isVisible()
                and popup.rect().contains(popup.mapFromGlobal(global_pos))
            )
        except Exception:
            return False

    def eventFilter(self, obj, event) -> bool:  # noqa: N802
        hero_line = self.hero_combo.lineEdit() if hasattr(self, "hero_combo") else None
        backup_line = self.backup_combo.lineEdit() if hasattr(self, "backup_combo") else None
        backup_popup = (
            self._backup_completer.popup()
            if hasattr(self, "_backup_completer")
            else None
        )
        if obj is backup_popup and event.type() == QEvent.Type.Hide:
            QTimer.singleShot(0, self._restore_fallback_panel_size)
        refocus_events = (QEvent.Type.FocusIn, QEvent.Type.MouseButtonPress)
        if event.type() in refocus_events:
            if obj is hero_line:
                QTimer.singleShot(0, self._reopen_hero_completions)
            elif obj is backup_line:
                QTimer.singleShot(0, self._reopen_backup_completions)
        if event.type() == QEvent.Type.MouseButtonPress:
            try:
                global_pos = event.globalPosition().toPoint()
            except Exception:
                global_pos = QPoint(0, 0)
            if getattr(self, "device_panel", None) is not None and self.device_panel.isVisible():
                inside_panel = self.device_panel.rect().contains(
                    self.device_panel.mapFromGlobal(global_pos)
                )
                inside_chip = self.btn_device_chip.rect().contains(
                    self.btn_device_chip.mapFromGlobal(global_pos)
                )
                inside_combo_popup = self._combo_popup_contains(
                    self.device_combo, global_pos
                )
                if not (inside_panel or inside_chip or inside_combo_popup):
                    self._hide_device_panel()
            if getattr(self, "fallback_panel", None) is not None and self.fallback_panel.isVisible():
                inside_panel = self.fallback_panel.rect().contains(
                    self.fallback_panel.mapFromGlobal(global_pos)
                )
                inside_button = self.btn_fallback_settings.rect().contains(
                    self.btn_fallback_settings.mapFromGlobal(global_pos)
                )
                inside_combo_popup = self._combo_popup_contains(
                    self.backup_combo, global_pos
                )
                if not (inside_panel or inside_button or inside_combo_popup):
                    self._hide_fallback_panel()
        return super().eventFilter(obj, event)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        panel = getattr(self, "device_panel", None)
        if panel is not None and panel.isVisible():
            self._position_device_panel()
        fallback_panel = getattr(self, "fallback_panel", None)
        if fallback_panel is not None and fallback_panel.isVisible():
            self._position_fallback_panel()
        toast = getattr(self, "toast_label", None)
        if toast is not None and not toast.isHidden():
            self._position_toast()

    def _set_emulator_state(self, state: str) -> None:
        self._emulator_state = state
        if state == "checking":
            self.emulator_chip.setText("● 检测中…")
            self.emulator_chip.setStyleSheet(
                "color: #fbbf24; background: #2b2213; border: 1px solid #6b5226;"
                "border-radius: 13px; padding: 5px 12px; font-weight: 600;"
            )
            self.btn_connect.setProperty("state", state)
            self._repolish(self.btn_connect)
            self._update_device_chip()
            self.btn_connect.setEnabled(True)
            return

        if state == "connected":
            self._emulator_connected = True
            self.emulator_chip.setText("● 已连接")
            self.emulator_chip.setStyleSheet(
                "color: #4ade80; background: #10281d; border: 1px solid #24573f;"
                "border-radius: 13px; padding: 5px 12px; font-weight: 600;"
            )
            self.btn_connect.setText("断开连接")
            self.btn_connect.setToolTip(
                "断开当前 ADB 连接并暂停自动重连（不会关闭模拟器或游戏）"
            )
            self.device_combo.setEnabled(False)
        elif state == "paused":
            self._emulator_connected = False
            self.emulator_chip.setText("● 已断开")
            self.emulator_chip.setStyleSheet(
                "color: #cbd5e1; background: #1a2633; border: 1px solid #3a4d5f;"
                "border-radius: 13px; padding: 5px 12px; font-weight: 600;"
            )
            self.btn_connect.setText("连接模拟器")
            self.btn_connect.setToolTip("连接或切换到下拉框中选择的模拟器")
            self.device_combo.setEnabled(True)
        else:
            self._emulator_connected = False
            self.emulator_chip.setText("● 未连接（自动重试中）")
            self.emulator_chip.setStyleSheet(
                "color: #fca5a5; background: #321c22; border: 1px solid #6b2c36;"
                "border-radius: 13px; padding: 5px 12px; font-weight: 600;"
            )
            self.btn_connect.setText("连接模拟器")
            self.btn_connect.setToolTip("连接或切换到下拉框中选择的模拟器")
            self.device_combo.setEnabled(True)
        self.btn_connect.setProperty("state", state)
        self._repolish(self.btn_connect)
        self._update_device_chip()
        self.btn_connect.setEnabled(True)
        self.btn_refresh_devices.setEnabled(True)
        self.btn_preview.setEnabled(True)

    def _refresh_emulator(
        self,
        do_connect: bool = False,
        manual: bool = False,
        action: Optional[str] = None,
    ) -> None:
        if action is None:
            action = "connect" if do_connect else "check"
        if self._adb_worker is not None:
            try:
                if self._adb_worker.isRunning():
                    if manual:
                        self.statusBar().showMessage("正在检测模拟器，请稍候…", 2000)
                    return
            except RuntimeError:
                self._adb_worker = None
        self._adb_manual = bool(manual)
        serial = self._current_serial()
        self._adb_action_serial = serial
        if manual or self._emulator_connected is None:
            self._set_emulator_state("checking")
            if action == "connect":
                self.btn_connect.setText("连接中…")
            elif action == "disconnect":
                self.btn_connect.setText("断开中…")
                self.btn_connect.setProperty("state", "connected")
                self._repolish(self.btn_connect)
                self.emulator_chip.setText("● 正在断开…")
        if manual and action in ("connect", "disconnect"):
            self.device_combo.setEnabled(False)
        worker = AdbWorker(
            self.runtime.get("adb_exe", ""),
            serial,
            action=action,
            parent=self,
        )
        worker.result.connect(self._on_adb_result)
        worker.finished.connect(lambda w=worker: self._clear_adb_worker(w))
        self._adb_worker = worker
        worker.start()

    def _clear_adb_worker(self, worker: AdbWorker) -> None:
        if self._adb_worker is worker:
            self._adb_worker = None
        worker.deleteLater()

    def _on_adb_result(self, connected: bool, note: str, action: str, devices) -> None:
        was_connected = self._emulator_connected
        serial = self._adb_action_serial or self._current_serial()
        self._update_device_combo(devices, preferred=serial)

        if action == "disconnect":
            self._adb_manual = False
            self._auto_connect_paused = True
            self._set_emulator_state("paused")
            self._show_toast(
                f"已断开 {serial}，自动重连已暂停",
                "info",
                3800,
            )
            return

        if action == "list":
            self._adb_manual = False
            if connected:
                self._set_emulator_state("connected")
            elif self._auto_connect_paused:
                self._set_emulator_state("paused")
            else:
                self._set_emulator_state("disconnected")
            online = [s for s, st in (devices or []) if st == "device"]
            self._show_toast(
                f"已刷新设备列表：{len(online)} 台在线"
                if online
                else "已刷新设备列表：未检测到在线设备",
                "info" if online else "warning",
                3000,
            )
            return

        if connected:
            if serial and self.runtime.get("adb_serial") != serial:
                self._apply_serial(serial)
            self._auto_connect_paused = False
            self._set_emulator_state("connected")
        else:
            self._set_emulator_state("paused" if self._auto_connect_paused else "disconnected")

        if connected and was_connected is not True and not self._adb_manual:
            self._show_toast(f"已连接模拟器：{serial}", "success", 3200)
        if self._adb_manual:
            self._adb_manual = False
            if connected:
                self._show_toast(f"已连接模拟器：{serial}", "success", 3200)
            elif not self._auto_connect_paused:
                self._show_toast(
                    f"未检测到 {serial}，请确认 MuMu 已启动后重试",
                    "error",
                    5600,
                )

    def _on_connect_clicked(self) -> None:
        if self._emulator_connected:
            self._disconnect_emulator()
        else:
            self._connect_selected_device()

    def _connect_selected_device(self) -> None:
        serial = self._current_serial()
        if not serial:
            self._show_toast("请先选择或输入模拟器 ADB 地址", "warning", 4200)
            return
        self._apply_serial(serial)
        self._auto_connect_paused = False
        self._refresh_emulator(True, manual=True, action="connect")

    def _disconnect_emulator(self) -> None:
        serial = self._adb_action_serial or str(
            self.runtime.get("adb_serial") or self._current_serial()
        )
        self._auto_connect_paused = True
        self._adb_action_serial = serial
        self._refresh_emulator(False, manual=True, action="disconnect")

    def _refresh_device_list(self) -> None:
        self._refresh_emulator(False, manual=False, action="list")

    def _on_device_activated(self, _index: int) -> None:
        serial = self._current_serial()
        self._apply_serial(serial)
        if not self._auto_connect_paused and not self._emulator_connected:
            self._refresh_emulator(False, manual=False, action="check")

    def _on_device_edited(self) -> None:
        serial = self._current_serial()
        if serial:
            self._apply_serial(serial)

    def _on_emulator_timer(self) -> None:
        if self._auto_connect_paused:
            return
        if self._emulator_connected is True:
            self._refresh_emulator(False, manual=False, action="check")
        else:
            self._refresh_emulator(True, manual=False, action="connect")

    def _on_preview_clicked(self) -> None:
        if self._screencap_worker is not None:
            try:
                if self._screencap_worker.isRunning():
                    return
            except RuntimeError:
                self._screencap_worker = None
        if not self._emulator_connected:
            self._show_toast("请先连接模拟器，再查看画面预览", "warning", 4200)
            return
        serial = self._current_serial()
        self.btn_preview.setEnabled(False)
        self.btn_preview.setText("截图中…")
        worker = ScreencapWorker(
            self.runtime.get("adb_exe", ""),
            serial,
            parent=self,
        )
        worker.result.connect(self._on_screencap_result)
        worker.finished.connect(lambda w=worker: self._clear_screencap_worker(w))
        self._screencap_worker = worker
        worker.start()

    def _clear_screencap_worker(self, worker: ScreencapWorker) -> None:
        if self._screencap_worker is worker:
            self._screencap_worker = None
        worker.deleteLater()

    def _on_screencap_result(self, ok: bool, data: bytes, err: str, serial: str) -> None:
        self.btn_preview.setEnabled(True)
        self.btn_preview.setText("画面预览")
        if not ok:
            self._show_toast(
                f"无法获取 {serial} 的画面：{err or '未知错误'}",
                "error",
                5200,
            )
            return
        pixmap = QPixmap()
        if not pixmap.loadFromData(data):
            self._show_toast("截图数据无法解析为图片", "error", 4500)
            return
        dialog = PreviewDialog(serial, pixmap, self)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        dialog.show()
        dialog.raise_()
        dialog.activateWindow()

    def _ensure_emulator_for_start(self) -> bool:
        if not self.runtime.get("adb_exe"):
            self._show_toast(
                "找不到 adb.exe，请检查模拟器运行环境",
                "error",
                5200,
            )
            return False
        serial = self._current_serial()
        self._apply_serial(serial)
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            adb_connect(self.runtime["adb_exe"], serial, timeout=6.0)
            ok = is_emulator_connected(self.runtime["adb_exe"], serial, timeout=4.0)
        finally:
            QApplication.restoreOverrideCursor()
        if ok:
            self._auto_connect_paused = False
            self._set_emulator_state("connected")
            self._update_device_combo(
                list_adb_devices(self.runtime["adb_exe"], timeout=4.0),
                preferred=serial,
            )
            return True
        self._set_emulator_state("paused" if self._auto_connect_paused else "disconnected")
        self._show_toast(
            f"未检测到 {serial}，请先启动 MuMu 并连接模拟器",
            "error",
            5600,
        )
        return False

    # ---------------------------------------------------------------- runner
    def _init_runner(self) -> None:
        self.bridge = Bridge(self)
        self.bridge.line.connect(self._on_log_line)
        self.bridge.state.connect(self._on_state)
        self.bridge.finished.connect(self._on_finished)
        self.runner = ScriptRunner(
            project_root=self.project_root,
            python_exe=self.runtime.get("python_exe", ""),
            adb_exe=self.runtime.get("adb_exe", ""),
            on_line=self.bridge.line.emit,
            on_state=self.bridge.state.emit,
            on_finished=self.bridge.finished.emit,
        )

    def _init_timers(self) -> None:
        self.ui_timer = QTimer(self)
        self.ui_timer.timeout.connect(self._tick)
        self.ui_timer.start(500)

        self.stats_timer = QTimer(self)
        self.stats_timer.timeout.connect(self._maybe_refresh_stats)
        self.stats_timer.start(2000)

        self.emulator_timer = QTimer(self)
        # 没连上时定时尝试 adb connect，用户启动 MuMu 后会自动连上
        self.emulator_timer.timeout.connect(self._on_emulator_timer)
        self.emulator_timer.start(8000)

    def _repolish(self, widget: QWidget) -> None:
        widget.style().unpolish(widget)
        widget.style().polish(widget)

    def _configure_main_button(
        self, text: str, style_name: str, enabled: bool, tip: str
    ) -> None:
        self.btn_main.setText(text)
        self.btn_main.setObjectName(style_name)
        self._repolish(self.btn_main)
        self.btn_main.setEnabled(enabled)
        self.btn_main.setToolTip(tip)

    def _set_running_ui(self, running: bool) -> None:
        if not running:
            self._configure_main_button(
                "▶ 开始循环",
                "primary",
                True,
                "启动 python wzry.py configs/config.win.yaml，循环刷熟练度",
            )
            self.chk_close_game.setEnabled(True)
            self.btn_single.setText("▶ 只跑一局")
            self.btn_single.setObjectName("tonal")
            self._repolish(self.btn_single)
            self.btn_single.setEnabled(True)
            self.btn_single.setToolTip("启动 python tools/run_one_match.py，只打一局")
            self.btn_force_stop.setEnabled(False)
            return

        if self._running_mode == "loop":
            if self._stop_after_requested:
                self.chk_close_game.setEnabled(False)
                self._configure_main_button(
                    "⏳ 等待本局结束…",
                    "warning",
                    False,
                    "已请求在本局结束后停止；关闭游戏选项已锁定",
                )
            else:
                self.chk_close_game.setEnabled(True)
                self._configure_main_button(
                    "■ 停止（打完本局）",
                    "warning",
                    True,
                    "点击后在本局结束退出；是否关闭游戏由右侧复选框决定",
                )
        else:
            self.chk_close_game.setEnabled(True)
            self._configure_main_button(
                "⏳ 单局运行中…",
                "primary",
                False,
                "单局模式打完这一局会自动退出",
            )
        self.btn_single.setText("▶ 只跑一局")
        self.btn_single.setObjectName("tonal")
        self._repolish(self.btn_single)
        self.btn_single.setEnabled(False)
        self.btn_force_stop.setEnabled(True)

    def _on_main_clicked(self) -> None:
        if self.runner.is_running():
            if self._running_mode == "loop":
                self._on_stop_after_match()
        else:
            self._start("loop")

    def _start(self, mode: str) -> None:
        if self.runner.is_running():
            return
        self._hide_device_panel()
        self._hide_fallback_panel()
        if self._close_when_finished:
            self._close_when_finished = False

        # 如果已经有其它 autowzry 进程（例如从旧 bat 启动的），先提示
        my_pid = self.runner.pid
        others = [p for p in find_running_script_pids(self.project_root) if p != my_pid]
        if others:
            self._show_toast(
                "已有脚本在运行（PID: "
                + ", ".join(str(p) for p in others)
                + "），请先结束它",
                "warning",
                5200,
            )
            return

        if not self._save_config(silent=True):
            return
        if not self._ensure_emulator_for_start():
            return

        self._log_lines.clear()
        self.log_view.clear()
        self._parser = LogParser()
        self._state = RunState(phase="启动中")
        self._running_mode = mode
        self._session_start_mono = time.monotonic()
        self._session_frozen = None
        self._session_start_wall = time.time()
        self._stats = {}
        self._stats_mtime = 0.0
        self._stop_after_requested = False
        self._reset_cards_for_start()
        self._set_running_ui(True)

        try:
            pid = self.runner.start(mode)
        except Exception as exc:
            self._running_mode = None
            self._session_start_mono = None
            self._set_running_ui(False)
            self._show_toast(f"启动失败：{exc}", "error", 6000)
            return

        mode_text = "循环模式" if mode == "loop" else "单局模式"
        backup_text = self._selected_backup_hero() or BACKUP_NONE_LABEL
        self.statusBar().showMessage(f"运行中 · {mode_text} · PID {pid}")
        self._add_log_line(
            f"[GUI] 已启动 {mode_text}（PID {pid}），配置："
            f"{self.hero_combo.currentText().strip()} / 备用 {backup_text}"
            f" / {self._difficulty_label(self._current_difficulty())}",
            key=True,
        )

    def _reset_cards_for_start(self) -> None:
        self.card_game.set_value("未开始")
        self.card_phase.set_value("启动中")
        self.card_session.set_value("00:00")
        self.card_game_time.set_value("--:--")
        self.card_done.set_value("0 局")
        self.card_avg.set_value("--")

    def _on_stop_after_match(self) -> None:
        if not self.runner.is_running():
            return
        if self._running_mode != "loop":
            self.statusBar().showMessage("单局模式打完这一局会自动退出", 4000)
            return
        close_game = self.chk_close_game.isChecked()
        if self.runner.request_stop_after_match(close_game=close_game):
            self._stop_after_requested = True
            self._set_running_ui(True)
            effect = "关闭游戏" if close_game else "保留游戏"
            self.statusBar().showMessage(f"已请求：打完本局后停止（{effect}）")
            self._add_log_line(
                f"[GUI] 已请求：打完本局后停止（{effect}）",
                key=True,
            )
        else:
            self._show_toast(
                "无法写入停止文件，请稍后重试或使用“强制停止”",
                "error",
                5200,
            )

    def _on_force_stop(self) -> None:
        if not self.runner.is_running():
            return
        self._add_log_line("[GUI] 正在强制停止脚本…", key=True)
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            code = self.runner.force_stop()
        finally:
            QApplication.restoreOverrideCursor()
        self._add_log_line(f"[GUI] 已强制停止（退出码 {code}）", key=True)
        self.statusBar().showMessage(f"已强制停止（退出码 {code}）")
        self._set_running_ui(False)
        self._running_mode = None

    def _on_finished(self, code: int) -> None:
        if self._session_start_mono is not None:
            self._session_frozen = time.monotonic() - self._session_start_mono
        self._running_mode = None
        self._set_running_ui(False)
        self._maybe_refresh_stats(force=True)
        self._add_log_line(f"[GUI] 脚本已停止（退出码 {code}）", key=True)
        self.statusBar().showMessage(f"脚本已停止（退出码 {code}）")
        if self._stop_after_requested:
            self.runner.clear_stop_file()
            self._stop_after_requested = False
        if self._close_when_finished:
            self._close_when_finished = False
            self.close()

    # ------------------------------------------------------------------ logs
    def _on_log_line(self, line: str) -> None:
        key = is_key_line(line)
        self._add_log_line(line, key=key)

    def _add_log_line(self, line: str, key: Optional[bool] = None) -> None:
        if key is None:
            key = is_key_line(line)
        self._log_lines.append((bool(key), line))
        if self.chk_key_only.isChecked() and not key:
            return
        self.log_view.appendPlainText(line)
        if self.chk_autoscroll.isChecked():
            sb = self.log_view.verticalScrollBar()
            sb.setValue(sb.maximum())

    def _on_key_only_toggled(self, _checked: bool) -> None:
        self.log_view.clear()
        for key, line in self._log_lines:
            if self.chk_key_only.isChecked() and not key:
                continue
            self.log_view.appendPlainText(line)
        if self.chk_autoscroll.isChecked():
            sb = self.log_view.verticalScrollBar()
            sb.setValue(sb.maximum())

    def _on_open_log(self) -> None:
        runtime_dir = get_runtime_dir(self.project_root)
        path = runtime_dir / "result.0.txt"
        legacy = self.project_root / "result.0.txt"
        if not path.is_file() and legacy.is_file():
            path = legacy
        if not path.is_file():
            self._show_toast("还没有生成运行日志", "info", 3500)
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    # ----------------------------------------------------------------- state
    def _on_state(self, state: RunState) -> None:
        self._state = state
        self._apply_state_to_ui(state)

    def _apply_state_to_ui(self, state: RunState) -> None:
        self.card_game.set_value(f"第 {state.game_no} 局" if state.game_no else "未开始")
        color = "#f87171" if state.error else ("#fbbf24" if state.crash else None)
        self.card_phase.set_value(state.phase or "未运行", color)
        stats_done = int(self._stats.get("games_done", 0) or 0)
        done = max(int(state.games_done), stats_done)
        self.card_done.set_value(f"{done} 局")
        avg = self._stats.get("avg_min")
        self.card_avg.set_value(f"{float(avg):.1f} 分钟" if avg is not None else "--")

    def _tick(self) -> None:
        running = self.runner.is_running()
        if running and self._session_start_mono is not None:
            self.card_session.set_value(
                fmt_duration(time.monotonic() - self._session_start_mono)
            )
        elif self._session_frozen is not None:
            self.card_session.set_value(fmt_duration(self._session_frozen))

        st = self._state
        if running and st.game_started_at is not None:
            self.card_game_time.set_value(
                fmt_duration(time.time() - float(st.game_started_at))
            )
        elif st.last_duration_min is not None:
            self.card_game_time.set_value(f"{float(st.last_duration_min):.1f} 分钟")
        elif not running and self._session_start_mono is None:
            self.card_game_time.set_value("--:--")

    def _maybe_refresh_stats(self, force: bool = False) -> None:
        if self._session_start_wall is None:
            return
        runtime_dir = get_runtime_dir(self.project_root)
        path = runtime_dir / "循环统计.txt"
        legacy = self.project_root / "循环统计.txt"
        if not path.is_file() and legacy.is_file():
            path = legacy
        try:
            mtime = path.stat().st_mtime
        except FileNotFoundError:
            return
        except Exception:
            return
        # 只接受本次启动之后更新的统计，避免一启动就显示上一次的旧数据
        if mtime < self._session_start_wall - 2.0:
            return
        if not force and mtime == self._stats_mtime:
            return
        self._stats_mtime = mtime
        stats = read_stats_file(path)
        if not stats:
            return
        self._stats = stats
        self._apply_state_to_ui(self._state)

    # ------------------------------------------------------------ close events
    def _stop_adb_worker(self) -> None:
        if self._adb_worker is None:
            return
        try:
            if self._adb_worker.isRunning():
                self._adb_worker.wait(1500)
        except Exception:
            pass
        if self._screencap_worker is not None:
            try:
                if self._screencap_worker.isRunning():
                    self._screencap_worker.wait(2000)
            except Exception:
                pass

    def closeEvent(self, event) -> None:  # noqa: N802
        if self.runner.is_running():
            box = QMessageBox(self)
            box.setIcon(QMessageBox.Icon.Question)
            box.setWindowTitle("脚本正在运行")
            box.setText("autowzry 脚本仍在运行。你希望怎么退出？")
            wait_btn = box.addButton("打完本局后退出", QMessageBox.ButtonRole.AcceptRole)
            kill_btn = box.addButton(
                "强制停止并退出", QMessageBox.ButtonRole.DestructiveRole
            )
            cancel_btn = box.addButton("取消", QMessageBox.ButtonRole.RejectRole)
            box.setDefaultButton(cancel_btn)
            box.exec()
            clicked = box.clickedButton()
            if clicked == wait_btn:
                if self._running_mode == "loop":
                    close_game = self.chk_close_game.isChecked()
                    if not self.runner.request_stop_after_match(
                        close_game=close_game
                    ):
                        self._show_toast(
                            "无法写入停止文件，请稍后再试",
                            "error",
                            4500,
                        )
                        event.ignore()
                        return
                    self._stop_after_requested = True
                    self._set_running_ui(True)
                    effect = "关闭游戏" if close_game else "保留游戏"
                    self.statusBar().showMessage(
                        f"已请求：打完本局后退出（{effect}）"
                    )
                self._close_when_finished = True
                event.ignore()
                return
            if clicked == kill_btn:
                QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
                try:
                    self.runner.force_stop()
                finally:
                    QApplication.restoreOverrideCursor()
                self._stop_adb_worker()
                event.accept()
                return
            event.ignore()
            return
        self._stop_adb_worker()
        event.accept()


def enable_dark_titlebar(window: QMainWindow) -> None:
    """Windows 10/11：让系统标题栏也跟随深色主题（失败则静默忽略）。"""
    if sys.platform != "win32":
        return
    try:
        import ctypes

        hwnd = int(window.winId())
        dwmapi = ctypes.windll.dwmapi
        for attr in (20, 19):  # DWMWA_USE_IMMERSIVE_DARK_MODE（新旧版本编号不同）
            value = ctypes.c_int(1)
            if dwmapi.DwmSetWindowAttribute(
                hwnd, attr, ctypes.byref(value), ctypes.sizeof(value)
            ) == 0:
                break
        try:
            # Windows 11：标题栏颜色 = #0b1117（COLORREF 为 0x00BBGGRR）
            color = ctypes.c_int(0x0017110B)
            dwmapi.DwmSetWindowAttribute(
                hwnd, 35, ctypes.byref(color), ctypes.sizeof(color)
            )
        except Exception:
            pass
    except Exception:
        pass


def main(argv: Optional[List[str]] = None) -> int:
    set_windows_app_id()
    app = QApplication(argv if argv is not None else sys.argv)
    app.setApplicationName("autowzry 可视化启动器")
    app.setWindowIcon(load_app_icon())
    app.setStyle("Fusion")
    app.setStyleSheet(APP_QSS)
    app.setFont(QFont("Microsoft YaHei UI", 9))
    window = MainWindow()
    screen = app.primaryScreen()
    if screen is not None:
        geo = screen.availableGeometry()
        window.move(geo.center() - window.rect().center())
    window.show()
    enable_dark_titlebar(window)
    window.raise_()
    window.activateWindow()

    def _bring_to_front() -> None:
        window.raise_()
        window.activateWindow()

    QTimer.singleShot(200, _bring_to_front)
    return app.exec()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        err = traceback.format_exc()
        try:
            (Path(__file__).resolve().parent / "gui_error.log").write_text(
                err, encoding="utf-8"
            )
        except Exception:
            pass
        try:
            _app = QApplication.instance() or QApplication(sys.argv)
            QMessageBox.critical(None, "autowzry GUI 启动失败", err)
        except Exception:
            pass
        raise
