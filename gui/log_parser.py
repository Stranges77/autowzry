# -*- coding: utf-8 -*-
"""解析 autowzry 的日志行，得到当前局数 / 阶段 / 用时等界面状态。"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass, field, fields
from pathlib import Path
from typing import Any, Dict, Optional

_PREFIX_RE = re.compile(r"^\[[^\]]*\][^>]*>\s*")
_START_RE = re.compile(r"第\s*(\d+)\s*局\s*开始")
_END_RE = re.compile(r"第\s*(\d+)\s*局\s*结束")
_NEW_DUR_RE = re.compile(r"本局用时\s*([0-9.]+)\s*分钟")
_OLD_DUR_RE = re.compile(r"用时\s*([0-9.]+)\s*分钟")

KEYWORDS = (
    "已选中[",
    "匹配到[",
    "未匹配到[",
    "调整分路",
    "开始结束人机匹配",
    "判断对战中:正在对战",
    "判断对战中:没有对战",
    "闪退",
    "Traceback",
    "Error in single_execute",
    "脚本已退出",
    "返回房间",
    "房间元素成功",
    "判断大厅中",
    "进入大厅",
    "加载游戏界面",
    "超时",
    "失败",
)


def strip_prefix(line: str) -> str:
    """去掉 TimeECHO 加的 [MM-DD HH:MM:SS]0> 前缀。"""
    return _PREFIX_RE.sub("", line, count=1).strip()


def is_key_line(line: str) -> bool:
    """粗筛关键行（GUI 的“只看关键行”用）。"""
    text = strip_prefix(line)
    if not text:
        return False
    if _START_RE.search(text) or _END_RE.search(text):
        return True
    return any(k in text for k in KEYWORDS)


@dataclass
class RunState:
    phase: str = "未运行"
    game_no: int = 0
    games_done: int = 0
    game_started_at: Optional[float] = None
    last_duration_min: Optional[float] = None
    crash: bool = False
    error: bool = False
    last_event: str = ""
    last_update: float = field(default_factory=time.time)

    def copy(self) -> "RunState":
        return RunState(**{f.name: getattr(self, f.name) for f in fields(self)})


class LogParser:
    """把逐行日志转换为界面需要的状态；纯 Python，方便单元测试。"""

    def __init__(self) -> None:
        self.state = RunState()

    def snapshot(self) -> RunState:
        return self.state.copy()

    def reset(self, phase: str = "未运行") -> None:
        self.state = RunState(phase=phase)

    def feed(self, line: str, now: Optional[float] = None) -> RunState:
        now = time.time() if now is None else now
        text = strip_prefix(line)
        if not text:
            return self.snapshot()
        st = self.state
        st.last_update = now
        st.last_event = text

        m = _START_RE.search(text)
        if m:
            st.game_no = int(m.group(1))
            st.game_started_at = now
            st.last_duration_min = None
            st.games_done = max(st.games_done, st.game_no - 1)
            st.phase = "准备（进房间）"
            st.crash = False
            st.error = False
            return self.snapshot()

        m = _END_RE.search(text)
        if m:
            n = int(m.group(1))
            st.games_done = max(st.games_done, n)
            st.game_no = max(st.game_no, n)
            dm = _NEW_DUR_RE.search(text) or _OLD_DUR_RE.search(text)
            if dm:
                try:
                    st.last_duration_min = float(dm.group(1))
                except ValueError:
                    pass
            st.game_started_at = None
            st.phase = "等待下一局"
            return self.snapshot()

        if "闪退" in text:
            st.crash = True
            st.phase = "闪退恢复中"
        elif "Traceback" in text or "Error in single_execute" in text:
            st.error = True
            st.phase = "异常"
        elif "脚本已退出" in text:
            st.phase = "已退出"
        elif "进入人机匹配房间" in text:
            st.phase = "进房间"
        elif "已选中[" in text:
            st.phase = "选英雄成功"
        elif "匹配到[" in text and "未匹配到" not in text:
            st.phase = "选英雄"
        elif "加载游戏中" in text:
            st.phase = "加载对局"
        elif "开始结束人机匹配" in text or "判断对战中:正在对战" in text:
            st.phase = "对战中"
        elif "判断对战中:没有对战" in text:
            st.phase = "结算中"
        elif "返回房间" in text or "房间元素成功" in text:
            st.phase = "返回房间"
        elif "判断大厅中" in text or "进入大厅" in text:
            st.phase = "返回大厅"
        return self.snapshot()


def read_stats_file(path: Path) -> Dict[str, Any]:
    """读取 循环统计.txt。解析失败或不存在时返回空字典。"""
    p = Path(path)
    if not p.is_file():
        return {}
    try:
        text = p.read_text(encoding="utf-8-sig", errors="replace")
    except Exception:
        return {}
    out: Dict[str, Any] = {}
    for line in text.splitlines():
        if ":" not in line and "：" not in line:
            continue
        m = re.match(r"^\s*([^:：]+?)\s*[:：]\s*(.*)$", line)
        if not m:
            continue
        key = m.group(1).strip()
        val = m.group(2).strip()
        if key == "更新时间":
            out["update_time"] = val
        elif key == "启动时间":
            out["start_time"] = val
        elif key == "已打局数":
            mm = re.search(r"(\d+)", val)
            if mm:
                out["games_done"] = int(mm.group(1))
        elif key == "本局用时":
            mm = re.search(r"([0-9.]+)", val)
            if mm:
                out["last_game_min"] = float(mm.group(1))
        elif key == "平均每局":
            mm = re.search(r"([0-9.]+)", val)
            if mm:
                out["avg_min"] = float(mm.group(1))
        elif key == "已运行":
            mm = re.search(r"([0-9.]+)", val)
            if mm:
                out["run_min"] = float(mm.group(1))
    return out
