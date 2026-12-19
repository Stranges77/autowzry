# -*- coding: utf-8 -*-
"""添加英雄对话框的冒烟测试（不连模拟器、不改真实卡片库）。"""
import io
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PIL import Image, ImageDraw  # noqa: E402
from PySide6.QtGui import QFont  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from gui.hero_library import read_csv_rows  # noqa: E402
from gui.main import APP_QSS, AddHeroDialog  # noqa: E402


def main() -> int:
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(APP_QSS)
    app.setFont(QFont("Microsoft YaHei UI", 9))

    tmp = tempfile.TemporaryDirectory()
    try:
        root = Path(tmp.name)
        (root / "assets").mkdir()
        Image.new("RGB", (76, 76), (90, 100, 110)).save(
            root / "assets" / "hero_已有.png"
        )

        shot = Image.new("RGB", (1920, 1080), (15, 22, 30))
        draw = ImageDraw.Draw(shot)
        draw.rectangle((1024, 324, 1176, 476), fill=(220, 80, 60))
        draw.rectangle((1060, 360, 1140, 440), fill=(80, 200, 120))
        buf = io.BytesIO()
        shot.save(buf, format="PNG")

        dlg = AddHeroDialog(
            root,
            initial_image_bytes=buf.getvalue(),
            source_label="冒烟测试模拟器",
            adb_exe="",
            serial="",
        )
        dlg.show()
        app.processEvents()
        assert dlg._image is not None
        assert dlg.size_spin.value() == 152

        popup_calls = []
        originals = {
            name: getattr(QMessageBox, name)
            for name in ("warning", "information", "question", "critical")
        }

        def reject_popup(*args, **kwargs):
            popup_calls.append(args)
            raise AssertionError(f"不应弹出系统消息框: {args}")

        for name in originals:
            setattr(QMessageBox, name, staticmethod(reject_popup))
        try:
            # 未选择头像：错误直接显示在对话框内
            dlg._on_save()
            assert dlg.error_label.isVisible()
            assert "点击新英雄" in dlg.error_label.text()

            dlg._on_image_clicked(1100, 400)
            app.processEvents()
            assert dlg._crop_box is not None

            # 同名卡片第一次点击只进入界面内覆盖确认，第二次才真正覆盖
            dlg.name_edit.setText("已有")
            app.processEvents()
            dlg._on_save()
            assert dlg._pending_overwrite_name == "已有"
            assert dlg.btn_save.text() == "确认覆盖并保存"
            assert "已经存在" in dlg.error_label.text()

            dlg.name_edit.setText("测试英雄")
            app.processEvents()
            assert dlg._pending_overwrite_name == ""
            assert dlg.btn_save.text() == "保存到英雄库"
        finally:
            for name, original in originals.items():
                setattr(QMessageBox, name, original)

        preview_dir = ROOT / "runtime" / "cap"
        preview_dir.mkdir(parents=True, exist_ok=True)
        dlg.grab().save(str(preview_dir / "gui_add_hero.png"))

        original_info = QMessageBox.information
        QMessageBox.information = staticmethod(reject_popup)
        try:
            dlg._on_save()
        finally:
            QMessageBox.information = original_info
        app.processEvents()
        assert not popup_calls, "添加流程中不应该弹出系统消息框"

        card = root / "assets" / "hero_测试英雄.png"
        assert dlg.added_name == "测试英雄"
        assert card.is_file()
        with Image.open(card) as saved:
            assert saved.size == (76, 76)
        rows = read_csv_rows(root)
        assert any(r["英雄名"] == "测试英雄" for r in rows)
        print("Add-hero dialog smoke OK ->", card)
        return 0
    finally:
        tmp.cleanup()


if __name__ == "__main__":
    sys.exit(main())
