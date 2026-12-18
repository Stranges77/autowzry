# -*- coding: utf-8 -*-
"""
重启游戏并返回大厅的诊断工具。

用法：
  python tools\test_restart_to_lobby.py

会强制重启《王者荣耀》，等待登录页、点击“开始游戏”、关闭当前活动弹窗，
最后确认大厅“对战”入口稳定可见。不会开始匹配。
"""
import os
import sys
import time

import cv2

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
os.chdir(BASE)

import wzry
from airtest.core.helper import G


def patch_snapshot_orientation():
    original = G.DEVICE.snapshot

    def fixed(*args, **kwargs):
        screen = original(*args, **kwargs)
        if screen is not None and hasattr(screen, "shape") and screen.shape[0] > screen.shape[1]:
            screen = cv2.rotate(screen, cv2.ROTATE_90_CLOCKWISE)
        return screen

    G.DEVICE.snapshot = fixed


def save_screen(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    screen = G.DEVICE.snapshot()
    if screen is None:
        return False
    ok, encoded = cv2.imencode(".png", screen)
    if not ok:
        return False
    encoded.tofile(path)
    return True


def main():
    wzry.Settings.Config(os.path.join(BASE, "configs", "config.win.yaml"))
    wzry.Settings.info("test_restart_to_lobby")
    task = wzry.wzry_task()
    patch_snapshot_orientation()
    if task.移动端.resolution[0] < task.移动端.resolution[1]:
        task.移动端.resolution = (max(task.移动端.resolution), min(task.移动端.resolution))

    started = time.time()
    result = task.重启并登录()
    elapsed = time.time() - started
    lobby_ok = task.当前在大厅()
    output = os.path.join(BASE, "runtime", "cap", "restart_result.png")
    saved = save_screen(output)

    print(f"restart_result={result} lobby_ok={lobby_ok} elapsed={elapsed:.1f}s screenshot={saved}")
    print(f"当前界面={task.当前界面}")
    return 0 if result and lobby_ok else 1


if __name__ == "__main__":
    sys.exit(main())
