# -*- coding: utf-8 -*-
"""
可视化启动器用到的文件读写：
  - gui/gui_config.json  : 自动化 Python / ADB / 设备地址
  - assets/hero_cards.csv: 英雄列表
  - configs/WZRY.0.运行模式.txt : 目标英雄 / 备用英雄 / 人机难度 / 结束后是否关游戏
  - runtime/循环统计.txt        : 对局统计（读取）
"""
from __future__ import annotations

import csv
import json
import os
import re
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

GUI_BLOCK_START = "# >>> GUI 设置（由可视化界面维护，下一局生效）"
GUI_BLOCK_END = "# <<< GUI 设置"
DEFAULT_HERO = "云缨"
DEFAULT_BACKUP_HERO = ""
BACKUP_NONE_LABEL = "不设置"
# 游戏内罕见字/常见输入误写 → 卡片库中的正式英雄名
HERO_NAME_ALIASES = {
    "蚩姹": "蚩奼",
    "云樱": "云缨",
    "安其拉": "安琪拉",
    "司空镇": "司空震",
    "阿古多": "阿古朵",
}
DIFFICULTY_OPTIONS = [
    (1, "倔强青铜"),
    (2, "荣耀黄金"),
    (3, "永恒钻石"),
    (4, "至尊星耀"),
    (5, "最终试炼"),
]
RUN_MODE_FILENAME = "WZRY.0.运行模式.txt"
CONFIG_DIR_NAME = "configs"
RUNTIME_DIR_NAME = "runtime"

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_HERO_RE = re.compile(r'^self\.刷熟练度英雄\s*=\s*(["\'])(.*?)\1')
_BACKUP_HERO_RE = re.compile(r'^self\.备用英雄\s*=\s*(["\'])(.*?)\1')
_DIFF_RE = re.compile(r"^self\.人机难度\s*=\s*(\d+)")
_CLOSE_GAME_RE = re.compile(
    r"^self\.停止时关闭游戏\s*=\s*(True|False|true|false|1|0)\b"
)


def get_project_root() -> Path:
    return _PROJECT_ROOT


def _detect_python() -> str:
    candidates: List[str] = []
    env_python = os.environ.get("AUTOWZRY_PYTHON", "").strip()
    if env_python:
        candidates.append(env_python)

    # Windows 的 py 启动器可以列出所有已安装 Python；优先选择 3.8，
    # 因为当前自动化依赖在 Python 3.8 环境中验证。
    if os.name == "nt":
        launcher = shutil.which("py")
        if launcher:
            try:
                kwargs: Dict[str, Any] = dict(
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=3,
                )
                kwargs["creationflags"] = 0x08000000
                out = subprocess.run([launcher, "-0p"], **kwargs).stdout or ""
                found: List[Tuple[int, str]] = []
                for line in out.splitlines():
                    m = re.search(r"([A-Za-z]:\\.*python(?:\.exe)?)", line)
                    if not m:
                        continue
                    path = m.group(1).strip()
                    if os.path.isfile(path):
                        found.append((0 if "-V:3.8" in line else 1, path))
                candidates.extend(path for _, path in sorted(found))
            except Exception:
                pass

    for name in ("python", "python3"):
        found = shutil.which(name)
        if found:
            candidates.append(found)
    candidates.append(sys.executable)
    for path in candidates:
        if path and os.path.isfile(path):
            return path
    return sys.executable


def _detect_adb(root: Path) -> str:
    candidates = [
        root / "tools" / "adb" / "adb.exe",
        root / "tools" / "adb.exe",
    ]
    for path in candidates:
        if path.is_file():
            return str(path)
    return shutil.which("adb") or ""


def get_gui_config_path(project_root: Optional[Path] = None) -> Path:
    root = Path(project_root) if project_root else get_project_root()
    return root / "gui" / "gui_config.json"


def load_runtime_paths(project_root: Optional[Path] = None, save: bool = True) -> Dict[str, str]:
    """读取（首次自动检测并保存）运行需要的路径配置。"""
    root = Path(project_root) if project_root else get_project_root()
    cfg_path = get_gui_config_path(root)
    data: Dict[str, Any] = {}
    if cfg_path.is_file():
        try:
            data = json.loads(cfg_path.read_text(encoding="utf-8-sig"))
        except Exception:
            data = {}

    python_exe = str(data.get("python_exe") or "")
    if not python_exe or not os.path.isfile(python_exe):
        python_exe = _detect_python()
    adb_exe = str(data.get("adb_exe") or "")
    if not adb_exe or not os.path.isfile(adb_exe):
        adb_exe = _detect_adb(root)
    serial = str(data.get("adb_serial") or "127.0.0.1:5555")

    cfg = {
        "python_exe": python_exe,
        "adb_exe": adb_exe,
        "adb_serial": serial,
    }
    if save and cfg != data:
        try:
            cfg_path.parent.mkdir(parents=True, exist_ok=True)
            cfg_path.write_text(
                json.dumps(cfg, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
        except Exception:
            pass
    return cfg


def save_runtime_paths(paths: Dict[str, Any], project_root: Optional[Path] = None) -> None:
    """保存运行时路径配置（主要保存用户选择的模拟器地址）。"""
    root = Path(project_root) if project_root else get_project_root()
    cfg_path = get_gui_config_path(root)
    data = {
        "python_exe": str(paths.get("python_exe") or ""),
        "adb_exe": str(paths.get("adb_exe") or ""),
        "adb_serial": str(paths.get("adb_serial") or "127.0.0.1:5555"),
    }
    try:
        cfg_path.parent.mkdir(parents=True, exist_ok=True)
        cfg_path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    except Exception:
        pass


def load_heroes(project_root: Optional[Path] = None) -> List[str]:
    """从 assets/hero_cards.csv 读取英雄名列表（保留文件顺序，去重）。"""
    root = Path(project_root) if project_root else get_project_root()
    csv_path = root / "assets" / "hero_cards.csv"
    names: List[str] = []
    seen = set()
    if csv_path.is_file():
        try:
            with open(csv_path, "r", encoding="utf-8-sig", newline="") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    name = (row.get("英雄名") or "").strip()
                    if not name:
                        # 兼容没有表头的文件：取第一列
                        vals = list(row.values())
                        if vals:
                            name = str(vals[0] or "").strip()
                    if name and name not in seen:
                        seen.add(name)
                        names.append(name)
        except Exception:
            names = []
    if not names:
        assets = root / "assets"
        if assets.is_dir():
            for p in sorted(assets.glob("hero_*.png")):
                name = p.stem[len("hero_"):]
                if name and name not in seen:
                    seen.add(name)
                    names.append(name)
    return names


def normalize_hero_text(text: str) -> str:
    """统一全半角/大小写并去掉输入中的空格，供英雄搜索使用。"""
    return "".join(
        unicodedata.normalize("NFKC", str(text or "")).split()
    ).casefold()


def resolve_hero_alias(query: str, heroes: List[str]) -> str:
    """返回唯一匹配的正式英雄名（支持常见异体字/错字别名）；无匹配返回空字符串。"""
    normalized = normalize_hero_text(query)
    if not normalized:
        return ""
    alias = HERO_NAME_ALIASES.get(normalized)
    if alias and alias in heroes:
        return alias
    for hero in heroes:
        if normalize_hero_text(hero) == normalized:
            return hero
    return ""


def search_hero_names(query: str, heroes: List[str]) -> List[str]:
    """
    输入任意关键字即时筛选英雄：
      1. 正式名完全匹配 / 别名纠正优先；
      2. 英雄名包含关键字；
      3. 两字以上且只有单个字误写时，给出同首字、长度接近的少量候选项。
    """
    normalized = normalize_hero_text(query)
    if not normalized:
        return []
    alias = HERO_NAME_ALIASES.get(normalized)
    exact = [
        hero for hero in heroes
        if normalize_hero_text(hero) == normalized
    ]
    contains = [
        hero for hero in heroes
        if normalized in normalize_hero_text(hero)
    ]
    result: List[str] = []
    for hero in ([alias] if alias in heroes else []) + exact + contains:
        if hero not in result:
            result.append(hero)
    if result:
        return result
    if len(normalized) >= 2:
        first = normalized[0]
        near = [
            hero for hero in heroes
            if normalize_hero_text(hero)[:1] == first
            and abs(len(normalize_hero_text(hero)) - len(normalized)) <= 1
        ]
        return near[:8]
    return []


def hero_card_path(hero: str, project_root: Optional[Path] = None) -> Optional[Path]:
    root = Path(project_root) if project_root else get_project_root()
    assets = root / "assets"
    for filename in (f"hero_{hero}.png", f"tpl_hero_{hero}.png", f"hero_{hero}.PNG"):
        p = assets / filename
        if p.is_file():
            return p
    return None


def get_run_mode_path(project_root: Optional[Path] = None) -> Path:
    root = Path(project_root) if project_root else get_project_root()
    path = root / CONFIG_DIR_NAME / RUN_MODE_FILENAME
    legacy = root / RUN_MODE_FILENAME
    # 兼容旧版本把运行模式文件直接放在项目根目录的情况。
    if not path.is_file() and legacy.is_file():
        return legacy
    return path


def get_runtime_dir(project_root: Optional[Path] = None) -> Path:
    root = Path(project_root) if project_root else get_project_root()
    return root / RUNTIME_DIR_NAME


def read_run_mode(project_root: Optional[Path] = None) -> Dict[str, Any]:
    """读取当前生效的目标英雄/备用英雄/难度/结束选项（跳过注释，后面赋值优先）。"""
    path = get_run_mode_path(project_root)
    hero = DEFAULT_HERO
    backup_hero = DEFAULT_BACKUP_HERO
    difficulty = 1
    close_game_on_stop = False
    if path.is_file():
        try:
            text = path.read_text(encoding="utf-8-sig")
        except Exception:
            text = ""
        for line in text.splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            m = _HERO_RE.match(stripped)
            if m:
                hero = m.group(2)
            m = _BACKUP_HERO_RE.match(stripped)
            if m:
                backup_hero = m.group(2).strip()
            m = _DIFF_RE.match(stripped)
            if m:
                try:
                    n = int(m.group(1))
                    if 1 <= n <= 5:
                        difficulty = n
                except ValueError:
                    pass
            m = _CLOSE_GAME_RE.match(stripped)
            if m:
                close_game_on_stop = m.group(1).lower() in ("true", "1")
    return {
        "hero": hero,
        "backup_hero": backup_hero,
        "difficulty": difficulty,
        "close_game_on_stop": close_game_on_stop,
    }


def write_run_mode(
    hero: str,
    difficulty: int,
    project_root: Optional[Path] = None,
    *,
    backup_hero: str = DEFAULT_BACKUP_HERO,
    close_game_on_stop: bool = False,
) -> Path:
    """
    把目标英雄/备用英雄/难度/结束选项写进 WZRY.0.运行模式.txt 末尾的 GUI 管理块。
    保留文件里原有的注释和其他配置；重复保存只保留一个 GUI 块。
    注意：文件按行顺序执行，写在末尾的赋值会覆盖前面的同名赋值。
    """
    hero = (hero or "").strip()
    backup_hero = (backup_hero or "").strip()
    if not hero:
        raise ValueError("英雄名不能为空")
    if hero_card_path(hero, project_root) is None:
        raise ValueError(f"没有找到英雄卡片模板: assets/hero_{hero}.png")
    if backup_hero:
        if backup_hero == hero:
            raise ValueError("备用英雄不能与目标英雄相同")
        if hero_card_path(backup_hero, project_root) is None:
            raise ValueError(
                f"没有找到备用英雄卡片模板: assets/hero_{backup_hero}.png"
            )
    difficulty = int(difficulty)
    if difficulty not in (1, 2, 3, 4, 5):
        raise ValueError("人机难度必须是 1~5")

    path = get_run_mode_path(project_root)
    text = ""
    if path.is_file():
        text = path.read_text(encoding="utf-8-sig")
    eol = "\r\n" if "\r\n" in text else "\n"

    out_lines: List[str] = []
    inside = False
    for line in text.splitlines():
        s = line.strip()
        if s == GUI_BLOCK_START:
            inside = True
            continue
        if s == GUI_BLOCK_END:
            inside = False
            continue
        if inside:
            continue
        out_lines.append(line)
    while out_lines and not out_lines[-1].strip():
        out_lines.pop()
    if out_lines:
        out_lines.append("")

    hero_literal = json.dumps(hero, ensure_ascii=False)
    backup_literal = json.dumps(backup_hero, ensure_ascii=False)
    out_lines.extend([
        GUI_BLOCK_START,
        f"self.刷熟练度英雄 = {hero_literal}",
        f"self.备用英雄 = {backup_literal}",
        f"self.人机难度 = {difficulty}",
        "self.青铜段位 = (self.人机难度 == 1)",
        f"self.停止时关闭游戏 = {bool(close_game_on_stop)}",
        GUI_BLOCK_END,
    ])
    new_text = eol.join(out_lines) + eol

    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        f.write(new_text)
    os.replace(str(tmp), str(path))
    return path


def difficulty_name(n: int) -> str:
    for num, name in DIFFICULTY_OPTIONS:
        if num == int(n):
            return name
    return ""
