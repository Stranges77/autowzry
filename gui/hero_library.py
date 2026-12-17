# -*- coding: utf-8 -*-
"""
英雄卡片入库工具：
  - 从截图裁剪头像（或接收已经裁剪好的图像）
  - 统一缩放到 76x76（960x540 半尺寸基准）
  - 保存 assets/hero_<英雄名>.png
  - 更新 assets/hero_cards.csv

只依赖 Pillow，GUI（Python 3.13）和命令行工具（Python 3.8）都能使用。
"""
from __future__ import annotations

import csv
import io
import os
import re
from pathlib import Path
from typing import Any, Dict, Iterable, Optional, Tuple

from PIL import Image, ImageStat

HERO_CARD_SIZE = 76
CSV_FIELDNAMES = ["英雄名", "文件", "原始头像", "来源图", "行", "列"]
_ILLEGAL_NAME = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
SATURATION_WARN_THRESHOLD = 40.0

_PROJECT_ROOT = Path(__file__).resolve().parent.parent


class HeroLibraryError(Exception):
    pass


class DuplicateHeroError(HeroLibraryError):
    pass


def get_assets_dir(project_root: Optional[Path] = None) -> Path:
    root = Path(project_root) if project_root else _PROJECT_ROOT
    return root / "assets"


def get_csv_path(project_root: Optional[Path] = None) -> Path:
    return get_assets_dir(project_root) / "hero_cards.csv"


def open_image_file(path: os.PathLike) -> Image.Image:
    with open(path, "rb") as f:
        im = Image.open(f)
        im.load()
    return im.convert("RGB")


def open_image_bytes(data: bytes) -> Image.Image:
    im = Image.open(io.BytesIO(data))
    im.load()
    return im.convert("RGB")


def default_crop_size(width: int, height: int) -> int:
    """按整屏截图比例估算头像边长：1920x1080 -> 152。"""
    return max(32, int(round(min(width, height) * 152.0 / 1080.0)))


def clamp_square_box(
    center_x: float, center_y: float, size: int, width: int, height: int
) -> Tuple[int, int, int, int]:
    """以点击点为中心裁一个不越界的正方形。"""
    size = max(8, min(int(size), int(width), int(height)))
    x1 = int(round(center_x - size / 2.0))
    y1 = int(round(center_y - size / 2.0))
    x1 = max(0, min(x1, int(width) - size))
    y1 = max(0, min(y1, int(height) - size))
    return x1, y1, x1 + size, y1 + size


def center_square_box(
    box: Iterable[float], width: int, height: int
) -> Tuple[int, int, int, int]:
    """把任意矩形框收成居中的正方形（用于 --box 或手动输入）。"""
    x1, y1, x2, y2 = [float(v) for v in box]
    x1, x2 = sorted((x1, x2))
    y1, y2 = sorted((y1, y2))
    x1 = max(0, min(int(round(x1)), width))
    x2 = max(0, min(int(round(x2)), width))
    y1 = max(0, min(int(round(y1)), height))
    y2 = max(0, min(int(round(y2)), height))
    if x2 - x1 < 8 or y2 - y1 < 8:
        raise HeroLibraryError("裁剪区域太小")
    side = min(x2 - x1, y2 - y1)
    cx = (x1 + x2) / 2.0
    cy = (y1 + y2) / 2.0
    return clamp_square_box(cx, cy, side, width, height)


def crop_square(image: Image.Image, box: Tuple[int, int, int, int]) -> Image.Image:
    x1, y1, x2, y2 = box
    if x2 - x1 != y2 - y1:
        box = center_square_box(box, image.width, image.height)
    x1, y1, x2, y2 = box
    crop = image.crop((x1, y1, x2, y2))
    if crop.width < 8 or crop.height < 8:
        raise HeroLibraryError("裁剪区域太小")
    return crop


def mean_saturation(image: Image.Image) -> float:
    small = image.convert("HSV").resize((32, 32))
    return float(ImageStat.Stat(small.getchannel("S")).mean[0])


def validate_hero_name(name: str) -> str:
    name = (name or "").strip()
    if not name:
        raise HeroLibraryError("英雄名不能为空")
    if len(name) > 20:
        raise HeroLibraryError("英雄名过长")
    if _ILLEGAL_NAME.search(name):
        raise HeroLibraryError('英雄名不能包含 \\ / : * ? " < > | 等字符')
    if name.endswith("."):
        raise HeroLibraryError("英雄名不能以句点结尾")
    return name


def read_csv_rows(project_root: Optional[Path] = None) -> list:
    path = get_csv_path(project_root)
    if not path.is_file():
        return []
    rows = []
    try:
        with open(path, "r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                if not (row.get("英雄名") or "").strip():
                    continue
                rows.append({k: (row.get(k) or "").strip() for k in CSV_FIELDNAMES})
    except Exception:
        return []
    return rows


def _write_csv_rows(rows: list, project_root: Optional[Path] = None) -> Path:
    path = get_csv_path(project_root)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDNAMES)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in CSV_FIELDNAMES})
    os.replace(tmp, path)
    return path


def hero_exists(name: str, project_root: Optional[Path] = None) -> bool:
    name = (name or "").strip()
    if not name:
        return False
    if any(row.get("英雄名") == name for row in read_csv_rows(project_root)):
        return True
    return (get_assets_dir(project_root) / f"hero_{name}.png").is_file()


def save_hero_card(
    hero_name: str,
    crop_image: Image.Image,
    project_root: Optional[Path] = None,
    overwrite: bool = False,
    source: str = "manual",
) -> Dict[str, Any]:
    """把裁剪好的头像保存为英雄卡片，并同步 hero_cards.csv。"""
    name = validate_hero_name(hero_name)
    if crop_image is None:
        raise HeroLibraryError("没有英雄头像图片")
    if crop_image.width < 8 or crop_image.height < 8:
        raise HeroLibraryError("头像图片太小")
    if crop_image.width != crop_image.height:
        side = min(crop_image.width, crop_image.height)
        left = (crop_image.width - side) // 2
        top = (crop_image.height - side) // 2
        crop_image = crop_image.crop((left, top, left + side, top + side))

    assets_dir = get_assets_dir(project_root)
    assets_dir.mkdir(parents=True, exist_ok=True)
    target = assets_dir / f"hero_{name}.png"
    rows = read_csv_rows(project_root)
    exists = target.exists() or any(row.get("英雄名") == name for row in rows)
    if exists and not overwrite:
        raise DuplicateHeroError(f"英雄“{name}”已经存在。")

    resized = crop_image.convert("RGB").resize(
        (HERO_CARD_SIZE, HERO_CARD_SIZE), Image.Resampling.LANCZOS
    )
    tmp = target.with_name(target.name + ".tmp")
    resized.save(tmp, format="PNG")
    os.replace(tmp, target)

    found = False
    for row in rows:
        if row.get("英雄名") == name:
            row.update({
                "文件": target.name,
                "原始头像": "manual",
                "来源图": source,
                "行": "0",
                "列": "0",
            })
            found = True
            break
    if not found:
        rows.append({
            "英雄名": name,
            "文件": target.name,
            "原始头像": "manual",
            "来源图": source,
            "行": "0",
            "列": "0",
        })
    csv_path = _write_csv_rows(rows, project_root)

    saturation = mean_saturation(crop_image)
    warning = ""
    if saturation < SATURATION_WARN_THRESHOLD:
        warning = "头像整体颜色偏灰，可能选到了已选中或不可选状态的英雄，请确认。"
    return {
        "name": name,
        "card_path": str(target),
        "csv_path": str(csv_path),
        "saturation": saturation,
        "warning": warning,
    }
