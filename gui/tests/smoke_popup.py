# -*- coding: utf-8 -*-
"""打开下拉框并截图，检查弹出列表的样式是否生效。"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PySide6.QtGui import QFont  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from gui.main import APP_QSS, MainWindow  # noqa: E402


def main() -> int:
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(APP_QSS)
    app.setFont(QFont("Microsoft YaHei UI", 9))

    win = MainWindow(auto_check_adb=False)
    win.show()
    app.processEvents()

    cap = ROOT / "runtime" / "cap"
    cap.mkdir(parents=True, exist_ok=True)
    win.grab().save(str(cap / "gui_styled.png"))
    print("window saved:", cap / "gui_styled.png")

    for name, combo in (
        ("hero", win.hero_combo),
        ("difficulty", win.difficulty_combo),
    ):
        combo.showPopup()
        app.processEvents()
        popup = combo.view().window()
        pix = popup.grab()
        path = cap / f"gui_popup_{name}.png"
        pix.save(str(path))
        img = pix.toImage()
        w, h = img.width(), img.height()
        samples = []
        for x, y in ((2, 2), (w // 2, 1), (w // 2, h // 2), (w // 2, h - 2)):
            if 0 <= x < w and 0 <= y < h:
                samples.append(img.pixelColor(x, y).name())
        print(name, "popup", w, "x", h, "samples", samples, "->", path)
        combo.hidePopup()
        app.processEvents()

    win.close()
    app.processEvents()
    return 0


if __name__ == "__main__":
    sys.exit(main())
