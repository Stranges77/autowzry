# -*- coding: utf-8 -*-
"""停止脚本时，是否同时关闭游戏的选择协议。

airtest_mobileauto 的停止文件只检查“文件是否存在”。我们在文件内容里附带
一个很小的标记，让 GUI 的“打完本局后停止”可以立即决定是否关闭游戏，
而不必等下一局重新读取配置。
"""
from __future__ import annotations

from pathlib import Path
from typing import Optional, Union

KEEP_GAME_MARKER = "stop:keep_game"
CLOSE_GAME_MARKER = "stop:close_game"


def make_stop_file_content(close_game: bool = False) -> str:
    """生成停止文件内容；默认保留游戏。"""
    return CLOSE_GAME_MARKER if close_game else KEEP_GAME_MARKER


def parse_close_game_choice(content: str) -> Optional[bool]:
    """解析停止文件里的选择；旧版普通 ``stop`` 内容返回 None。"""
    normalized = (content or "").strip().lower()
    if normalized.endswith("close_game"):
        return True
    if normalized.endswith("keep_game"):
        return False
    return None


def read_close_game_choice(
    stop_file: Optional[Union[str, Path]]
) -> Optional[bool]:
    """读取停止文件中的选择；文件不存在或内容无法识别时返回 None。"""
    if not stop_file:
        return None
    try:
        content = Path(stop_file).read_text(encoding="utf-8", errors="replace")
    except Exception:
        return None
    return parse_close_game_choice(content)


def should_close_game(
    stop_file: Optional[Union[str, Path]], configured: bool = False
) -> bool:
    """优先采用本次停止文件的显式选择，否则采用配置默认值。"""
    selected = read_close_game_choice(stop_file)
    return bool(configured) if selected is None else selected
