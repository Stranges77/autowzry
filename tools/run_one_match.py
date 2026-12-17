# -*- coding: utf-8 -*-
"""
只跑一局人机对局(跑完就退出, 不进入 RUN 的无限循环)

流程就是项目自带的单局入口: 进入人机匹配房间 -> 匹配 -> 选英雄(卡片匹配)
      -> 打一局 -> 结算(重点验证: 点击继续/返回房间 两个模板) -> 回房间

用法: python tools/run_one_match.py
"""
import os
import sys
import time

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
os.chdir(BASE)

import cv2
from airtest.core.helper import G

import wzry

CAP = os.path.join(BASE, "runtime", "cap")


def patch_snapshot_orientation():
    _orig = G.DEVICE.snapshot

    def _fixed(*a, **k):
        s = _orig(*a, **k)
        if s is not None and hasattr(s, "shape") and s.shape[0] > s.shape[1]:
            s = cv2.rotate(s, cv2.ROTATE_90_CLOCKWISE)
        return s

    G.DEVICE.snapshot = _fixed
    print("已应用截图方向补丁(竖屏->横屏)")


def shot(name):
    os.makedirs(CAP, exist_ok=True)
    p = os.path.join(CAP, name)
    s = G.DEVICE.snapshot()
    if s is not None:
        cv2.imwrite(p, s)
        print("  截图 ->", p)


def main():
    wzry.Settings.Config(os.path.join(BASE, "configs", "config.win.yaml"))
    wzry.Settings.info("run_one_match")
    print("初始化 wzry_task(与正常运行一致)...")
    task = wzry.wzry_task()
    patch_snapshot_orientation()
    if task.移动端.resolution[0] < task.移动端.resolution[1]:
        task.移动端.resolution = (max(task.移动端.resolution), min(task.移动端.resolution))
    print("分辨率:", task.移动端.resolution)
    wzry.run_class_command(self=task, command=task.Tool.readfile(task.运行模式FILE))
    # 与 RUN() 一致: 人机难度(1~5)是权威设置, 只有难度1没有次数限制
    task.青铜段位 = (int(getattr(task, "人机难度", 1)) == 1)
    print("本次参数: 对战模式=", task.对战模式, " 人机难度=", getattr(task, "人机难度", "?"),
          " 刷熟练度英雄=", getattr(task, "刷熟练度英雄", "?"), " 对战时间=", task.对战时间)
    shot("one_match_00_start.png")
    t0 = time.time()
    task.进行人机匹配对战循环()
    dt = time.time() - t0
    print("单局流程结束, 总用时 %.1f 分钟" % (dt / 60.0))
    shot("one_match_99_end.png")
    return 0


if __name__ == "__main__":
    sys.exit(main())
