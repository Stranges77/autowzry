# -*- coding: utf-8 -*-
"""
以子进程方式启动 autowzry，并读取它的实时输出。
GUI 与自动化核心分离：这里只负责启动 / 读取日志 / 停止，不导入 airtest。
"""
from __future__ import annotations

import os
import subprocess
import tempfile
import threading
from pathlib import Path
from typing import Callable, List, Optional, Tuple

from .log_parser import LogParser, RunState
from stop_policy import make_stop_file_content

CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0
STOP_FILE_NAME = ".tmp.barrier.EXIT.txt"


def get_stop_file_path() -> Path:
    """airtest_mobileauto 的停止文件（%TEMP%\\airtest_mobileauto\\.tmp.barrier.EXIT.txt）。"""
    return Path(tempfile.gettempdir()) / "airtest_mobileauto" / STOP_FILE_NAME


def _run_hidden(cmd: List[str], timeout: float = 4.0) -> subprocess.CompletedProcess:
    kwargs = dict(
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )
    if os.name == "nt":
        kwargs["creationflags"] = CREATE_NO_WINDOW
    return subprocess.run(cmd, **kwargs)


def adb_devices(adb_exe: str, timeout: float = 4.0) -> Tuple[bool, str]:
    if not adb_exe or not os.path.isfile(adb_exe):
        return False, "找不到 adb.exe"
    try:
        p = _run_hidden([adb_exe, "devices"], timeout=timeout)
        return p.returncode == 0, (p.stdout or "")
    except Exception as exc:
        return False, str(exc)


def parse_adb_devices(text: str) -> List[Tuple[str, str]]:
    """解析 `adb devices` 输出，返回 [(serial, state), ...]。"""
    devices: List[Tuple[str, str]] = []
    for line in (text or "").splitlines():
        line = line.strip()
        if not line or line.startswith("List of devices") or line.startswith("*"):
            continue
        parts = line.split()
        if len(parts) >= 2 and parts[1] in ("device", "offline", "unauthorized", "recovery"):
            devices.append((parts[0], parts[1]))
    return devices


def list_adb_devices(adb_exe: str, timeout: float = 4.0) -> List[Tuple[str, str]]:
    ok, out = adb_devices(adb_exe, timeout=timeout)
    return parse_adb_devices(out) if ok else []


def is_emulator_connected(adb_exe: str, serial: str, timeout: float = 4.0) -> bool:
    ok, out = adb_devices(adb_exe, timeout=timeout)
    if not ok:
        return False
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[0] == serial and parts[1] == "device":
            return True
    return False


def adb_connect(adb_exe: str, serial: str, timeout: float = 8.0) -> Tuple[bool, str]:
    if not adb_exe or not os.path.isfile(adb_exe):
        return False, "找不到 adb.exe"
    try:
        p = _run_hidden([adb_exe, "connect", serial], timeout=timeout)
        return p.returncode == 0, (p.stdout or "").strip()
    except Exception as exc:
        return False, str(exc)


def adb_disconnect(adb_exe: str, serial: str, timeout: float = 5.0) -> Tuple[bool, str]:
    if not adb_exe or not os.path.isfile(adb_exe):
        return False, "找不到 adb.exe"
    try:
        p = _run_hidden([adb_exe, "disconnect", serial], timeout=timeout)
        return p.returncode == 0, (p.stdout or "").strip()
    except Exception as exc:
        return False, str(exc)


def adb_screencap(adb_exe: str, serial: str, timeout: float = 10.0) -> Tuple[bool, bytes, str]:
    """截取指定模拟器画面，返回 PNG 原始字节。"""
    if not adb_exe or not os.path.isfile(adb_exe):
        return False, b"", "找不到 adb.exe"
    if not serial:
        return False, b"", "没有选择模拟器地址"
    kwargs = dict(stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)
    if os.name == "nt":
        kwargs["creationflags"] = CREATE_NO_WINDOW
    try:
        p = subprocess.run(
            [adb_exe, "-s", serial, "exec-out", "screencap", "-p"],
            **kwargs,
        )
        data = p.stdout or b""
        err = (p.stderr or b"").decode("utf-8", "replace").strip()
        if p.returncode == 0 and data.startswith(b"\x89PNG"):
            return True, data, ""
        return False, b"", err or "截图失败（模拟器可能未连接或正在占用）"
    except Exception as exc:
        return False, b"", str(exc)


def cleanup_adb_forwards(adb_exe: str, timeout: float = 5.0) -> None:
    if not adb_exe or not os.path.isfile(adb_exe):
        return
    try:
        _run_hidden([adb_exe, "forward", "--remove-all"], timeout=timeout)
    except Exception:
        pass


def find_running_script_pids(project_root: os.PathLike) -> List[int]:
    """查找已有的 autowzry 自动化脚本进程（支持 psutil 时）。"""
    try:
        import psutil
    except Exception:
        return []
    root = str(Path(project_root).resolve()).lower()
    found: List[int] = []
    for proc in psutil.process_iter(["pid", "name", "cmdline"]):
        try:
            name = (proc.info.get("name") or "").lower()
            if "python" not in name:
                continue
            cmd = proc.info.get("cmdline") or []
            joined = " ".join(cmd).lower()
            if "wzry.py" not in joined and "run_one_match.py" not in joined:
                continue
            try:
                cwd = (proc.cwd() or "").lower()
            except Exception:
                cwd = ""
            if root in joined.replace("/", "\\") or cwd == root:
                found.append(int(proc.info["pid"]))
        except Exception:
            continue
    return found


class ScriptRunner:
    """启动子进程、读取输出、请求停止/强制停止。回调在工作线程上调用。"""

    def __init__(
        self,
        project_root: os.PathLike,
        python_exe: str,
        adb_exe: str,
        on_line: Optional[Callable[[str], None]] = None,
        on_state: Optional[Callable[[RunState], None]] = None,
        on_finished: Optional[Callable[[int], None]] = None,
    ) -> None:
        self.project_root = Path(project_root)
        self.python_exe = python_exe
        self.adb_exe = adb_exe
        self.on_line = on_line
        self.on_state = on_state
        self.on_finished = on_finished
        self._proc: Optional[subprocess.Popen] = None
        self._thread: Optional[threading.Thread] = None
        self._parser = LogParser()
        self._mode: Optional[str] = None
        self._stop_requested = False

    @property
    def mode(self) -> Optional[str]:
        return self._mode

    @property
    def pid(self) -> Optional[int]:
        return self._proc.pid if self._proc is not None else None

    def is_running(self) -> bool:
        proc = self._proc
        return proc is not None and proc.poll() is None

    def start(self, mode: str) -> int:
        if mode not in ("loop", "single"):
            raise ValueError("mode must be 'loop' or 'single'")
        if self.is_running():
            raise RuntimeError("脚本已经在运行")

        # 清理上次遗留的停止文件；否则新进程一进循环就会退出
        try:
            get_stop_file_path().unlink()
        except Exception:
            pass

        self._parser = LogParser()
        self._mode = mode
        self._stop_requested = False

        if mode == "loop":
            cmd = [self.python_exe, "-u", "wzry.py", "configs/config.win.yaml"]
        else:
            cmd = [self.python_exe, "-u", os.path.join("tools", "run_one_match.py")]

        env = os.environ.copy()
        env["PYTHONUNBUFFERED"] = "1"
        env["PYTHONIOENCODING"] = "utf-8"

        kwargs = dict(
            cwd=str(self.project_root),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            env=env,
        )
        if os.name == "nt":
            kwargs["creationflags"] = CREATE_NO_WINDOW

        self._proc = subprocess.Popen(cmd, **kwargs)
        self._thread = threading.Thread(
            target=self._read_loop, args=(self._proc,), daemon=True
        )
        self._thread.start()
        return self._proc.pid

    def _read_loop(self, proc: subprocess.Popen) -> None:
        exit_code: Optional[int] = None
        try:
            stream = proc.stdout
            if stream is not None:
                for raw in stream:
                    line = raw.rstrip("\r\n")
                    try:
                        state = self._parser.feed(line)
                    except Exception:
                        state = self._parser.snapshot()
                    if self.on_line:
                        try:
                            self.on_line(line)
                        except Exception:
                            pass
                    if self.on_state:
                        try:
                            self.on_state(state)
                        except Exception:
                            pass
        except Exception as exc:
            if self.on_line:
                try:
                    self.on_line(f"[GUI] 读取脚本输出出错: {exc}")
                except Exception:
                    pass
        finally:
            try:
                if proc.stdout is not None:
                    proc.stdout.close()
            except Exception:
                pass
            try:
                exit_code = proc.wait()
            except Exception:
                exit_code = -1
            if self._proc is proc:
                self._proc = None
            if self.on_finished:
                try:
                    self.on_finished(-1 if exit_code is None else int(exit_code))
                except Exception:
                    pass

    def request_stop_after_match(self, close_game: bool = False) -> bool:
        """写停止文件；循环模式在本局结束后退出，并可选是否关闭游戏。"""
        if not self.is_running():
            return False
        try:
            p = get_stop_file_path()
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(
                make_stop_file_content(close_game=close_game),
                encoding="utf-8",
            )
            self._stop_requested = True
            return True
        except Exception:
            return False

    def clear_stop_file(self) -> None:
        try:
            get_stop_file_path().unlink()
        except Exception:
            pass

    def force_stop(self, wait_seconds: float = 10.0) -> int:
        """立即结束本 GUI 启动的子进程树，并清理 adb 端口转发。"""
        proc = self._proc
        if proc is None:
            return 0
        pid = proc.pid
        if os.name == "nt":
            try:
                _run_hidden(["taskkill", "/PID", str(pid), "/T", "/F"], timeout=wait_seconds)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass
        else:
            try:
                proc.terminate()
            except Exception:
                pass
        try:
            proc.wait(timeout=wait_seconds)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass
        cleanup_adb_forwards(self.adb_exe)
        return int(proc.returncode) if proc.returncode is not None else -1

    def wait(self, timeout: Optional[float] = None) -> Optional[int]:
        proc = self._proc
        if proc is None:
            return None
        try:
            return proc.wait(timeout=timeout)
        except Exception:
            return None
