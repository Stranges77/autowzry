# -*- coding: utf-8 -*-
"""
模板匹配验证工具 (autowzry)

用法:
  python tools/match_now.py                                   # 默认: runtime/cap/now.png + 3 张大厅/登录模板
  python tools/match_now.py <截图> <模板1> [模板2 ...]         # 校验指定模板(相对路径按 assets/ 解析)
  python tools/match_now.py --native <截图> <模板...>          # 只做原始尺寸匹配

说明:
  assets/ 里的模板是按 960x540 录制的半尺寸图, 脚本在 1920x1080 设备上运行时,
  airtest(cocos_min_strategy)会先把模板放大 2 倍再匹配。因此本工具同时输出:
    resize : 按 airtest 规则缩放模板后匹配  -> 与脚本实际运行一致(判定标准)
    native : 模板原始尺寸直接匹配           -> 等价 960x540 设备
  score > 0.8 视为匹配成功(airtest_mobileauto 中 ST.THRESHOLD = 0.8)。
"""
import os
import sys

import cv2

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(BASE, "assets")
DEFAULT_SCR = os.path.join(BASE, "runtime", "cap", "now.png")
DEFAULT_TPLS = [
    "tpl_hall_battle_new.png",
    "tpl_back_arrow_new.png",
    "tpl_login_start_new.png",
]
# assets 模板的录制分辨率(相对坐标 / record_pos 都基于它)
TPL_RESOLUTION = (960, 540)


def cocos_min_strategy_scale(sch_resolution, src_resolution, design_resolution=(960, 640)):
    """与 airtest Settings.RESIZE_METHOD(cocos_min_strategy) 完全一致的缩放比"""
    scale_sch = min(1.0 * sch_resolution[0] / design_resolution[0], 1.0 * sch_resolution[1] / design_resolution[1])
    scale_src = min(1.0 * src_resolution[0] / design_resolution[0], 1.0 * src_resolution[1] / design_resolution[1])
    return scale_src / scale_sch


def _load(path):
    img = cv2.imread(path, cv2.IMREAD_COLOR)
    if img is None:
        raise SystemExit(f"无法读取图片: {path}")
    return img


def best_match(tpl_path, screen, tag, resize=True):
    """返回 (score, center, (w,h)), 失败返回 (None, None, None)"""
    t = _load(tpl_path)
    sh, sw = screen.shape[:2]
    if resize:
        scale = cocos_min_strategy_scale(TPL_RESOLUTION, (sw, sh))
        w, h = max(1, int(t.shape[1] * scale)), max(1, int(t.shape[0] * scale))
        if (w, h) != (t.shape[1], t.shape[0]):
            t = cv2.resize(t, (w, h))
    h, w = t.shape[:2]
    if h > sh or w > sw:
        print(f"{tag}: 模板 ({w}x{h}) 大于屏幕 ({sw}x{sh}), 跳过")
        return None, None, None
    res = cv2.matchTemplate(screen, t, cv2.TM_CCOEFF_NORMED)
    _, mx, _, ml = cv2.minMaxLoc(res)
    center = (ml[0] + w // 2, ml[1] + h // 2)
    print(f"{'OK ' if mx > 0.8 else 'LOW'} {tag}: score={mx:.4f} center={center} tpl_size=({w}x{h})")
    return mx, center, (w, h)


def record_pos(center, screen):
    """由屏幕像素中心反算 autowzry/airtest 的 record_pos(基于 960x540)"""
    sh, sw = screen.shape[:2]
    return ((center[0] - sw / 2.0) / sw, (center[1] - sh / 2.0) / sw)


def main(argv):
    args = [a for a in argv[1:] if not a.startswith("--")]
    native_only = "--native" in argv
    if args:
        scr_path = args[0]
        tpls = args[1:]
    else:
        scr_path, tpls = DEFAULT_SCR, DEFAULT_TPLS
    if not os.path.isfile(scr_path):
        raise SystemExit(f"截图不存在: {scr_path}")
    if not tpls:
        raise SystemExit(__doc__)
    screen = _load(scr_path)
    sh, sw = screen.shape[:2]
    print(f"截图 {scr_path} size=({sw}x{sh}) " + ("横屏" if sw > sh else "竖屏(需旋转!)"))
    for name in tpls:
        tpl_path = name if (os.path.isabs(name) or os.path.isfile(name)) else os.path.join(ASSETS, name)
        if not os.path.isfile(tpl_path):
            print(f"{name}: 文件不存在 ({tpl_path})")
            continue
        print(f"--- {os.path.basename(tpl_path)} ---")
        if not native_only:
            _, center, _ = best_match(tpl_path, screen, "resize(airtest)", resize=True)
            if center:
                rx, ry = record_pos(center, screen)
                print(f"       record_pos=({rx:.4f}, {ry:.4f}) resolution=(960, 540)")
        best_match(tpl_path, screen, "native(原始尺寸)", resize=False)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
