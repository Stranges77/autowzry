# -*- coding: utf-8 -*-
"""从 gui/assets/autowzry.svg 生成 PNG 预览和多尺寸 Windows ICO。"""
from __future__ import annotations

import io
from pathlib import Path

from PIL import Image
from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QRectF
from PySide6.QtGui import QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

ROOT = Path(__file__).resolve().parent.parent
GUI_ASSETS = ROOT / "gui" / "assets"
SVG_PATH = GUI_ASSETS / "autowzry.svg"
PNG_PATH = GUI_ASSETS / "autowzry-256.png"
ICO_PATH = GUI_ASSETS / "autowzry.ico"
ICO_SIZES = (16, 24, 32, 48, 64, 128, 256)


def render_png(renderer: QSvgRenderer, size: int) -> Image.Image:
    image = QImage(size, size, QImage.Format.Format_ARGB32)
    image.fill(0)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
    renderer.render(painter, QRectF(0, 0, size, size))
    painter.end()

    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    if not image.save(buffer, "PNG"):
        raise RuntimeError(f"无法渲染 {size}px 图标")
    buffer.close()
    return Image.open(io.BytesIO(bytes(data))).convert("RGBA")


def main() -> int:
    if not SVG_PATH.is_file():
        raise SystemExit(f"找不到 SVG 源文件: {SVG_PATH}")
    renderer = QSvgRenderer(str(SVG_PATH))
    if not renderer.isValid():
        raise SystemExit(f"SVG 无法解析: {SVG_PATH}")

    png = render_png(renderer, 256)
    png.save(PNG_PATH)
    png.save(ICO_PATH, format="ICO", sizes=[(s, s) for s in ICO_SIZES])
    print(f"PNG: {PNG_PATH}")
    print(f"ICO: {ICO_PATH} ({', '.join(f'{s}px' for s in ICO_SIZES)})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
