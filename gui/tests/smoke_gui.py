# -*- coding: utf-8 -*-
"""
界面冒烟测试：
  .gui-venv\\Scripts\\python.exe gui\\tests\\smoke_gui.py
会创建主窗口并把截图保存到 runtime/cap/gui_smoke.png。
（如无桌面环境可设置 QT_QPA_PLATFORM=offscreen，但 offscreen 模式可能没有中文字体。）
"""
import os
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QEvent, QPoint, Qt  # noqa: E402
from PySide6.QtGui import QFocusEvent, QFont  # noqa: E402
from PySide6.QtWidgets import QApplication, QPlainTextEdit  # noqa: E402

from gui.main import APP_QSS, Bridge, MainWindow  # noqa: E402
from gui.log_parser import LogParser  # noqa: E402


def main() -> int:
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(APP_QSS)
    app.setFont(QFont("Microsoft YaHei UI", 9))

    # 验证后台线程 -> Qt 主线程的信号通路
    bridge = Bridge()
    received = []
    bridge.line.connect(received.append)
    th = threading.Thread(target=lambda: bridge.line.emit("bridge-thread-ok"))
    th.start()
    th.join()
    app.processEvents()
    assert received == ["bridge-thread-ok"], "跨线程信号未送达主线程"

    win = MainWindow(auto_check_adb=False)
    assert not win.windowIcon().isNull(), "窗口图标没有加载"
    assert any(size.width() == 256 for size in win.windowIcon().availableSizes())
    assert win.backup_combo.isEditable(), "备用英雄下拉框不可搜索"
    assert win.backup_combo.itemText(0) == "不设置"
    assert win.backup_combo.findText("云缨") > 0
    assert win.btn_fallback_settings.text().startswith("备用英雄")
    assert not win.fallback_panel.isVisible()
    assert (
        win.log_view.lineWrapMode()
        == QPlainTextEdit.LineWrapMode.WidgetWidth
    )
    assert (
        win.log_view.horizontalScrollBarPolicy()
        == Qt.ScrollBarPolicy.ScrollBarAlwaysOff
    )
    win._adb_action_serial = "127.0.0.1:5555"
    win._on_adb_result(
        True,
        "",
        "connect",
        [("127.0.0.1:5555", "device"), ("127.0.0.1:5557", "device")],
    )
    assert win.btn_connect.text() == "断开连接"
    assert not win.device_combo.isEnabled()
    win.show()
    app.processEvents()
    assert win.toast_label.isVisible(), "连接成功后的轻量提示没有显示"
    assert "已连接模拟器" in win.toast_label.text()
    row_widgets = (
        win.btn_fallback_settings,
        win.btn_add_hero,
        win.chk_close_game,
        win.config_status,
        win.btn_save_config,
    )
    row_left = [
        widget.mapTo(win.centralWidget(), widget.rect().topLeft()).x()
        for widget in row_widgets
    ]
    assert row_left == sorted(row_left), f"配置底栏顺序异常: {row_left}"
    win._show_fallback_panel()
    app.processEvents()
    assert win.fallback_panel.isVisible(), "备用英雄折叠面板没有展开"
    assert "仅当目标英雄未能选中" in win.fallback_hint.text()
    win._hide_fallback_panel()
    app.processEvents()

    # 模拟运行中的日志与状态，检查各个控件不会出错
    parser = LogParser()
    sample_lines = [
        "[09-16 17:54:32]0>  ●  第 18 局  开始        本次启动 15:03  ·  已运行 171 分钟",
        "[09-16 17:54:37]0>进入人机匹配房间",
        "[09-16 17:55:10]0>第1屏匹配到[云缨]卡片(500, 300)(匹配0.98, 整张模板, 尺度1.00), 已点击",
        "[09-16 17:55:15]0>已选中[云缨], 选英雄共耗时8.0s",
        "[09-16 17:56:00]0>开始结束人机匹配:5v5匹配",
        "[09-16 17:56:05]0>判断对战中:正在对战",
    ]
    for line in sample_lines:
        win._on_log_line(line)
        win._on_state(parser.feed(line))
    # 让截图里的时间卡片更接近运行中的样子
    win.card_session.set_value("02:05")
    win.card_game_time.set_value("04:12")
    win.card_done.set_value("17 局")
    app.processEvents()

    out = ROOT / "runtime" / "cap" / "gui_smoke.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    pix = win.grab()
    ok = pix.save(str(out))
    app.processEvents()
    # 目标英雄搜索：关键字即时给出候选，常见误写字直接纠正到卡片库正式名称
    original_hero = win.hero_combo.currentText()
    win._on_hero_search_edited("蚩")
    assert "蚩奼" in win._hero_search_model.stringList()
    win.hero_combo.setEditText("蚩姹")
    win._on_hero_search_edited("蚩姹")
    assert win.hero_combo.currentText() == "蚩姹"
    assert win._hero_search_model.stringList() == ["蚩奼"]
    win._on_hero_completion_activated("蚩奼")
    assert win.hero_combo.currentText() == "蚩奼"
    assert not win.hero_preview.pixmap().isNull()
    win.hero_combo.setEditText("上官")
    win._on_hero_search_edited("上官")
    assert win.hero_combo.currentText() == "上官"
    assert win._hero_search_model.stringList() == ["上官婉儿"]
    win.hero_combo.setEditText(original_hero)
    # 配置校验只使用界面内提示，不弹系统模态框；错误名称不能写入配置
    original_backup = win.backup_combo.currentText()
    win.hero_combo.setEditText("不存在的英雄")
    app.processEvents()
    assert win.hero_combo.property("invalid") == "true"
    assert win._save_config(silent=True) is False
    assert "目标英雄" in win.config_status.text()
    win.hero_combo.setEditText(original_hero)
    win.backup_combo.setEditText("上关")
    app.processEvents()
    assert win.backup_combo.property("invalid") == "true"
    assert "不存在" in win.fallback_error.text()
    assert win._save_config(silent=True) is False
    assert "备用英雄" in win.config_status.text()
    # 两个输入同时错误时，两个字段和总状态都应同时显示错误
    win.hero_combo.setEditText("云")
    win.backup_combo.setEditText("安琪")
    app.processEvents()
    assert win.hero_combo.property("invalid") == "true"
    assert win.backup_combo.property("invalid") == "true"
    assert "备用英雄" in win.fallback_error.text()
    assert win.config_status.text() == "目标英雄和备用英雄均无效"
    assert win.fallback_panel.isVisible()
    # 重新聚焦输入框时，即使没有继续输入，也要重新显示当前关键字候选项
    win._hero_completer.popup().hide()
    QApplication.sendEvent(
        win.hero_combo.lineEdit(),
        QFocusEvent(QEvent.Type.FocusIn),
    )
    app.processEvents()
    app.processEvents()
    assert win._hero_completer.popup().isVisible()
    assert "云缨" in win._hero_search_model.stringList()
    combo_anchor = win.hero_combo.rect().translated(
        win.hero_combo.mapToGlobal(QPoint(0, 0))
    )
    popup_geo = win._hero_completer.popup().geometry()
    assert popup_geo.width() == win.hero_combo.width()
    popup_view = win._hero_completer.popup()
    popup_model = popup_view.model()
    visible_rows = min(5, popup_model.rowCount())
    row_height = popup_view.visualRect(popup_model.index(0, 0)).height()
    assert popup_geo.height() == row_height * visible_rows + popup_view.frameWidth() * 2
    assert (
        popup_geo.top() > combo_anchor.bottom()
        or popup_geo.bottom() < combo_anchor.top()
    )
    win._hero_completer.popup().hide()
    # 备用英雄候选框必须完整落在备用面板内，关闭后恢复面板原高度
    win.backup_combo.setEditText("")
    app.processEvents()
    panel_base_height = win.fallback_panel.height()
    win._reopen_backup_completions()
    app.processEvents()
    app.processEvents()
    backup_popup = win._backup_completer.popup()
    panel_origin = win.fallback_panel.mapToGlobal(QPoint(0, 0))
    panel_rect = (
        panel_origin.x(),
        panel_origin.y(),
        win.fallback_panel.width(),
        win.fallback_panel.height(),
    )
    backup_geo = backup_popup.geometry()
    assert backup_geo.left() >= panel_rect[0]
    assert backup_geo.right() <= panel_rect[0] + panel_rect[2] - 1
    assert backup_geo.top() >= panel_rect[1]
    assert backup_geo.bottom() <= panel_rect[1] + panel_rect[3] - 1
    backup_popup.hide()
    app.processEvents()
    app.processEvents()
    assert win.fallback_panel.height() == panel_base_height
    win.hero_combo.setEditText(original_hero)
    win.backup_combo.setEditText(original_backup)
    app.processEvents()
    assert win.hero_combo.property("invalid") == "false"
    assert win.backup_combo.property("invalid") == "false"
    win._hide_fallback_panel()
    # 超长报错必须折行，不能把横向滚动条重新撑出来
    win.log_view.appendPlainText("Traceback: " + "x" * 5000)
    app.processEvents()
    assert win.log_view.horizontalScrollBar().maximum() == 0
    # 主按钮必须能直接反映脚本状态
    win._running_mode = "loop"
    win._stop_after_requested = False
    win._set_running_ui(True)
    assert win.btn_main.text() == "■ 停止（打完本局）"
    assert win.btn_main.objectName() == "warning"
    assert win.btn_force_stop.isEnabled()
    assert not win.btn_single.isEnabled()
    win._stop_after_requested = True
    win._set_running_ui(True)
    assert win.btn_main.text() == "⏳ 等待本局结束…"
    assert not win.btn_main.isEnabled()
    win._running_mode = "single"
    win._stop_after_requested = False
    win._set_running_ui(True)
    assert win.btn_main.text() == "⏳ 单局运行中…"
    win._running_mode = None
    win._set_running_ui(False)
    assert win.btn_main.text() == "▶ 开始循环"
    # 断开连接后应暂停自动重连，并允许重新选择设备
    win._on_adb_result(False, "", "disconnect", [("127.0.0.1:5557", "device")])
    assert win.btn_connect.text() == "连接模拟器"
    assert win.device_combo.isEnabled()
    assert win._auto_connect_paused
    # 手动连接失败必须使用非阻塞提示，而不是系统模态弹窗
    win._adb_action_serial = "127.0.0.1:5555"
    win._adb_manual = True
    win._auto_connect_paused = False
    win._on_adb_result(False, "connection refused", "connect", [])
    app.processEvents()
    assert win.toast_label.isVisible()
    assert "未检测到 127.0.0.1:5555" in win.toast_label.text()
    assert win.toast_label.property("kind") == "error"
    app.processEvents()
    win.close()
    if not ok:
        print("screenshot save failed:", out)
        return 1
    print("GUI smoke OK ->", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
