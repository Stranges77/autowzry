# -*- coding: utf-8 -*-
"""
界面流程冒烟测试：不连模拟器、不打真实对局。
用临时目录里的桩 wzry.py 模拟一局，验证 MainWindow -> ScriptRunner -> 跨线程信号 -> 状态卡片/按钮状态。
"""
import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PySide6.QtGui import QFont  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from gui.main import APP_QSS, MainWindow  # noqa: E402
from gui.runner import ScriptRunner  # noqa: E402


STUB = """print('[09-16 17:54:32]0>  ●  第 1 局  开始        本次启动 15:03  ·  已运行 0 分钟', flush=True)
import time
time.sleep(0.15)
print('[09-16 17:54:37]0>进入人机匹配房间', flush=True)
time.sleep(0.15)
print('[09-16 17:54:40]0>已选中[云缨], 选英雄共耗时1.0s', flush=True)
time.sleep(0.15)
print('[09-16 17:54:41]0>开始结束人机匹配:5v5匹配', flush=True)
print('[09-16 17:54:42]0>判断对战中:正在对战', flush=True)
time.sleep(0.15)
print('[09-16 17:54:43]0>判断对战中:没有对战', flush=True)
print('[09-16 17:54:44]0>  ■  第 1 局  结束        本局用时 0.1 分钟  ·  已打 1 局  ·  共运行 0 分钟', flush=True)
"""


def main() -> int:
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(APP_QSS)
    app.setFont(QFont("Microsoft YaHei UI", 9))

    tmp = tempfile.TemporaryDirectory()
    try:
        root = Path(tmp.name)
        (root / "wzry.py").write_text(STUB, encoding="utf-8")
        (root / "configs").mkdir()
        (root / "configs" / "config.win.yaml").write_text(
            "mynode: 0\n", encoding="utf-8"
        )

        win = MainWindow(auto_check_adb=False)
        win.project_root = root
        win._ensure_emulator_for_start = lambda: True
        win._save_config = lambda silent: True
        win.runner = ScriptRunner(
            project_root=root,
            python_exe=sys.executable,
            adb_exe="",
            on_line=win.bridge.line.emit,
            on_state=win.bridge.state.emit,
            on_finished=win.bridge.finished.emit,
        )

        win._start("loop")
        deadline = time.time() + 10
        while time.time() < deadline:
            app.processEvents()
            if win._state.games_done >= 1 and not win.runner.is_running():
                break
            time.sleep(0.05)
        for _ in range(20):
            app.processEvents()
            time.sleep(0.02)

        print("phase:", win.card_phase.value_label.text())
        print("game:", win.card_game.value_label.text())
        print("done:", win.card_done.value_label.text())
        print("main_button:", win.btn_main.text(), "enabled:", win.btn_main.isEnabled())
        print("log_lines:", len(win._log_lines))
        assert win._state.games_done == 1, "未解析到第 1 局结束"
        assert "第 1 局" in win.card_game.value_label.text()
        assert win.btn_main.isEnabled(), "结束后主按钮没有恢复"
        assert win.btn_main.text() == "▶ 开始循环"
        assert win._log_lines, "日志没有进入界面"
        win.close()
        app.processEvents()
        print("GUI flow smoke OK")
        return 0
    finally:
        tmp.cleanup()


if __name__ == "__main__":
    sys.exit(main())
