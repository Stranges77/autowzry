# -*- coding: utf-8 -*-
"""
从截图添加或更新一个英雄卡片（保存 assets/hero_<英雄名>.png 并更新 hero_cards.csv）。

用法示例：
  python tools\add_hero_card.py --name 新英雄 --image runtime\cap\new_hero.png --click 1100,400
  python tools\add_hero_card.py --name 新英雄 --image runtime\cap\new_hero.png --box 1024,324,1176,476
  python tools\add_hero_card.py --name 新英雄 --image runtime\cap\裁好的头像.png

说明：
  - 1920x1080 整屏截图下，英雄头像的方形边长约 152 像素；--click 会自动按比例估算。
  - 如果截图已经被裁成局部图，请用 --box 指定头像的矩形框，或用 --size 指定边长。
  - 已存在同名英雄时默认拒绝覆盖，加 --overwrite 才覆盖。
"""
import argparse
import os
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from gui.hero_library import (  # noqa: E402
    DuplicateHeroError,
    HeroLibraryError,
    center_square_box,
    clamp_square_box,
    crop_square,
    default_crop_size,
    open_image_file,
    save_hero_card,
)


def _parse_pair(text: str, label: str):
    try:
        parts = [p.strip() for p in text.replace("，", ",").split(",") if p.strip()]
        if len(parts) != 2:
            raise ValueError
        return float(parts[0]), float(parts[1])
    except ValueError:
        raise argparse.ArgumentTypeError(f"{label} 格式应为 x,y，例如 1100,400")


def _parse_box(text: str):
    try:
        parts = [p.strip() for p in text.replace("，", ",").split(",") if p.strip()]
        if len(parts) != 4:
            raise ValueError
        return tuple(float(v) for v in parts)
    except ValueError:
        raise argparse.ArgumentTypeError("--box 格式应为 x1,y1,x2,y2，例如 1024,324,1176,476")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="从截图裁剪英雄头像并加入英雄卡片库",
    )
    parser.add_argument("--name", required=True, help="英雄名（必须和游戏内名称一致）")
    parser.add_argument("--image", required=True, help="截图或已裁剪头像的路径")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--click", help="头像中心点坐标 x,y（自动裁正方形）")
    group.add_argument("--box", help="头像矩形框 x1,y1,x2,y2（矩形会自动取中间正方形）")
    parser.add_argument("--size", type=int, default=0, help="配合 --click 使用的头像边长（像素）")
    parser.add_argument("--overwrite", action="store_true", help="允许覆盖同名英雄")
    parser.add_argument("--source", default="cli", help="记录来源，默认 cli")
    parser.add_argument(
        "--project-root",
        default=str(BASE),
        help="项目根目录（默认自动使用本脚本所在项目）",
    )
    args = parser.parse_args()

    try:
        project_root = Path(args.project_root).resolve()
        image = open_image_file(args.image)
        if args.box:
            box = center_square_box(_parse_box(args.box), image.width, image.height)
        elif args.click:
            cx, cy = _parse_pair(args.click, "--click")
            size = args.size or default_crop_size(image.width, image.height)
            box = clamp_square_box(cx, cy, size, image.width, image.height)
        else:
            if image.width != image.height:
                raise HeroLibraryError(
                    "图片不是正方形，请用 --click x,y 或 --box x1,y1,x2,y2 指定头像位置"
                )
            box = (0, 0, image.width, image.height)

        crop = crop_square(image, box)
        result = save_hero_card(
            args.name,
            crop,
            project_root=project_root,
            overwrite=args.overwrite,
            source=args.source,
        )
        print(f"已保存英雄卡片: {result['card_path']}")
        print(f"已更新清单    : {result['csv_path']}")
        print(f"头像饱和度    : {result['saturation']:.1f}")
        if result.get("warning"):
            print(f"警告: {result['warning']}")
        return 0
    except DuplicateHeroError as exc:
        print(f"错误: {exc}（如需覆盖请加 --overwrite）", file=sys.stderr)
        return 2
    except (HeroLibraryError, OSError, ValueError) as exc:
        print(f"错误: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
