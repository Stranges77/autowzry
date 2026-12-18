#!/usr/bin/env python3
# -*- coding: utf-8 -*-

# autowzry · 单账号 5v5 人机刷英雄熟练度工具（独立维护版）
# Original project Copyright (C) 2025 cndaqiang
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.

import sys
import os
import shutil
import traceback
import time

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_DIR = os.path.join(BASE_DIR, "configs")
RUNTIME_DIR = os.path.join(BASE_DIR, "runtime")
os.makedirs(CONFIG_DIR, exist_ok=True)
os.makedirs(RUNTIME_DIR, exist_ok=True)

try:
    from airtest_mobileauto import *
except ImportError:
    traceback.print_exc()
    print("模块 [airtest_mobileauto] 导入不存在，请安装 airtest_mobileauto")
    print("运行以下命令安装：")
    print("python -m pip install airtest_mobileauto --upgrade")
    raise ImportError("模块 [airtest_mobileauto] 导入失败")

# 在 Settings.Config 读取配置文件前，日志也先落到 runtime/，避免在根目录生成 result.0.txt。
Settings.logfile_dict = {0: os.path.join(RUNTIME_DIR, "result.0.txt")}
Settings.logfile = Settings.logfile_dict[0]

# Airtest 原生 text(): 通过 Yosemite 输入法输入中文, airtest_mobileauto 未导出该函数
from airtest.core.api import text

from stop_policy import should_close_game

def 安装Airtest单应性容错():
    """屏蔽 Airtest 特征点回退匹配中无意义的 OpenCV 堆栈。

    当模板匹配失败后，Airtest 会继续尝试 KAZE 等特征点匹配。画面中若有少量
    匹配点但几何关系退化，cv2.findHomography 会抛出 cv2.error(-28)。Airtest
    本来就会把它转换成 HomographyError 并视为“本次匹配失败”，但内置实现会
    先 print_exc()，导致日志和 GUI 反复出现看似严重的 Traceback。

    这里只替换单应矩阵计算：仍然抛出 Airtest 自己的 HomographyError，后续
    匹配策略和自动化流程完全不变，只是不再打印那条已确认无害的堆栈。
    """
    try:
        import cv2
        from airtest.aircv.error import HomographyError
    except Exception:
        return False

    def _safe_homography(sch_pts, src_pts):
        try:
            matrix, mask = cv2.findHomography(
                sch_pts, src_pts, cv2.RANSAC, 5.0
            )
        except Exception:
            raise HomographyError(
                "特征点几何关系不足，跳过本次特征匹配"
            ) from None
        if matrix is None or mask is None:
            raise HomographyError(
                "未得到有效单应矩阵，跳过本次特征匹配"
            )
        return matrix, mask

    installed = False
    try:
        from airtest.aircv import keypoint_base

        cls = keypoint_base.KeypointMatching
        if not getattr(cls, "_autowzry_safe_homography", False):
            def _find_homography(self, sch_pts, src_pts):
                return _safe_homography(sch_pts, src_pts)

            cls._find_homography = _find_homography
            cls._autowzry_safe_homography = True
        installed = True
    except Exception:
        pass

    # airtest.aircv.find_sift() 使用另一份全局函数；正常 Template 匹配走不到
    # 这里，但一并处理后，以后若显式调用 SIFT 也不会再刷同一种无害堆栈。
    try:
        from airtest.aircv import sift as aircv_sift

        if not getattr(aircv_sift, "_autowzry_safe_homography", False):
            aircv_sift._find_homography = _safe_homography
            aircv_sift._autowzry_safe_homography = True
        installed = True
    except Exception:
        pass
    return installed


安装Airtest单应性容错()


class wzry_runinfo:
    # 备注
    # 运行参数信息
    # 主要用于保存上一步的运行信息,对本步进行调整
    def __init__(self):
        self.对战模式 = "5v5匹配"
        self.runstep = -1
        self.jinristep = -1
        self.青铜段位 = False
        self.标准模式 = False
        self.触摸对战 = False
        self._starttime = time.time()

    def printinfo(self):
        TimeECHO(f"RUNINFO")
        TimeECHO(f"\t 对战模式 = {str(self.对战模式)}")
        TimeECHO(f"\t 自动停止 = 已禁用（仅手动停止）")
        TimeECHO(f"\t runstep = {str(self.runstep)}")
        TimeECHO(f"\t jinristep = {str(self.jinristep)}")
        TimeECHO(f"\t 青铜段位 = {str(self.青铜段位)}")
        TimeECHO(f"\t 标准模式 = {str(self.标准模式)}")
        TimeECHO(f"\t 触摸对战 = {str(self.触摸对战)}")

    def printtime(self, init=False):
        # 重置每日运行计时
        if init:
            self._starttime = time.time()
            return
        #
        TimeECHO(f"TIMEINFO第[{str(self.jinristep)}]局[{str(self.对战模式)}]用时[{(time.time() - self._starttime) / 60:.1f} 分钟]")
        self._starttime = time.time()

    def compare(self, other):
        if self.对战模式 != other.对战模式:
            TimeECHO(f"RUNINFO:对战模式变化->{str(self.对战模式)}")
            return False
        if "5v5匹配" in self.对战模式:
            if self.青铜段位 == other.青铜段位:
                if self.标准模式 == other.标准模式:
                    return True
                else:
                    TimeECHO(f"RUNINFO:标准模式变化->{str(self.标准模式)}")
                    return False
            else:
                TimeECHO(f"RUNINFO:青铜段位变化->{str(self.青铜段位)}")
                return False
        TimeECHO(f"RUNINFO:对战参数没有变化")
        return True


class wzry_figure:
    # 图片元素信息,
    # 方便更新,
    # 以及用于统一更新图片传递给所有进程
    def __init__(self, Tool=None):
        # 静态资源
        current_dir = os.path.dirname(os.path.abspath(__file__))
        assets_dir = os.path.join(current_dir, 'assets')
        Settings.figdirs.append(assets_dir)
        seen = set()
        Settings.figdirs = [x for x in Settings.figdirs if not (x in seen or seen.add(x))]
        if assets_dir not in G.BASEDIR:
            G.BASEDIR.insert(0, assets_dir)
        #
        self.Tool = DQWheel() if Tool == None else Tool
        # 一些图库, 后期使用图片更新
        self.网络不可用 = Template(r"tpl1720067196954.png", record_pos=(0.003, 0.045), resolution=(960, 540))
        self.登录界面开始游戏图标 = Template(os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "tpl_login_start_new.png"), record_pos=(-0.0104, 0.1563), resolution=(1920, 1080), threshold=0.9)
        self.登录界面年龄提示 = Template(r"tpl1729676388436.png", record_pos=(0.382, 0.198), resolution=(960, 540))
        self.大厅对战图标 = Template(os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "tpl_hall_battle_new.png"), record_pos=(-0.0620, 0.1406), resolution=(960, 540))
        self.大厅娱乐模式 = Template(r"tpl1723219381063.png", record_pos=(0.243, 0.14), resolution=(960, 540))
        self.大厅排位赛 = Template(r"tpl1739510088247.png", record_pos=(0.127, 0.127), resolution=(960, 540))
        self.进入5v5匹配 = Template(r"tpl1689666019941.png", record_pos=(-0.1927, 0.0953), resolution=(960, 540))
        self.进入人机匹配 = Template(r"tpl1689666034409.png", record_pos=(0.1016, 0.1875), resolution=(960, 540))
        # 人机选择图标
        self.人机模式界面 = Template(r"tpl1758765666177.png", record_pos=(0.3130, -0.0714), resolution=(960, 540))
        self.人机标准模式 = Template(r"tpl1702268393125.png", record_pos=(-0.3125, -0.0755), resolution=(960, 540))
        self.人机快速模式 = Template(r"tpl1689666057241.png", record_pos=(-0.3125, 0.0443), resolution=(960, 540))
        # 人机难度图标(1=倔强青铜 2=荣耀黄金 3=永恒钻石 4=至尊星耀 5=最终试炼)
        # 选哪个难度由 self.人机难度 决定(默认1=倔强青铜, 对局最快且无次数限制)
        self.人机难度图标 = {}
        self.人机难度图标[1] = Template(r"tpl_diff1.png", record_pos=(0.0141, -0.1469), resolution=(960, 540))
        self.人机难度图标[2] = Template(r"tpl_diff2.png", record_pos=(0.0109, -0.0604), resolution=(960, 540))
        self.人机难度图标[3] = Template(r"tpl_diff3.png", record_pos=(0.0078, 0.0260), resolution=(960, 540))
        self.人机难度图标[4] = Template(r"tpl_diff4.png", record_pos=(0.0047, 0.1125), resolution=(960, 540))
        self.人机难度图标[5] = Template(r"tpl_diff5.png", record_pos=(0.0016, 0.1990), resolution=(960, 540))
        # 兼容老名字(别处还在用)
        self.人机青铜段位 = self.人机难度图标[1]
        self.人机开始练习 = Template(r"tpl1700298996343.png", record_pos=(0.3255, 0.1630), resolution=(960, 540), threshold=0.9)
        # 开始图标和登录图标等很接近, 不要用于房间判断
        #
        self.房间中的开始按钮图标 = []
        self.房间中的开始按钮图标.append(Template(r"tpl1689666117573.png", record_pos=(0.1057, 0.2339), resolution=(960, 540), threshold=0.9))
        self.确定匹配按钮 = Template(r"tpl1689666290543.png", record_pos=(0.0, 0.20), resolution=(960, 540), threshold=0.8)  # y=0.17~0.20
        self.展开英雄列表 = Template(r"tpl1689666324375.png", record_pos=(-0.297, -0.022), resolution=(960, 540))
        self.房间中的取消匹配图标 = Template(r"tpl1732156694454.png", record_pos=(0.121, -0.263), resolution=(960, 540))
        #
        self.加载游戏界面 = Template(r"tpl1693143323624.png", record_pos=(0.003, -0.004), resolution=(960, 540))
        self.加载加油按钮 = Template(r"tpl1689666367752.png", record_pos=(0.42, -0.001), resolution=(960, 540))
        #
        self.大厅元素 = []
        self.大厅元素.append(self.大厅对战图标)
        self.大厅元素.append(self.大厅排位赛)
        self.大厅元素.append(self.大厅娱乐模式)
        #
        self.房间元素 = []
        self.房间元素.append(Template(r"tpl1690442701046.png", record_pos=(-0.0068, -0.0292), resolution=(960, 540)))
        self.房间元素.append(Template(r"tpl1700304317380.png", record_pos=(-0.38, -0.252), resolution=(960, 540)))
        self.房间元素.append(Template(r"tpl1691463676972.png", record_pos=(0.356, -0.258), resolution=(960, 540)))
        self.房间元素.append(Template(r"tpl1700304304172.png", record_pos=(0.39, -0.259), resolution=(960, 540)))
        # 对战页面元素
        self.普攻 = Template(r"tpl1689666416575.png", record_pos=(0.362, 0.2), resolution=(960, 540), threshold=0.9)
        self.移动 = Template(r"tpl1702267006237.png", record_pos=(-0.327, 0.16), resolution=(960, 540))
        self.钱袋 = Template(r"tpl1719485696322.png", record_pos=(-0.469, -0.059), resolution=(960, 540), threshold=0.9)
        self.普攻S = [self.普攻]  # 其他特色的攻击图标
        self.移动S = [self.移动]  # 其他特色的移动图标
        #
        self.对战图片元素 = []
        for i in self.普攻S[:1]:
            self.对战图片元素.append(i)
        for i in self.移动S:
            self.对战图片元素.append(i)
        self.对战图片元素.append(Template(r"tpl1719546803645.png", record_pos=(-0.005, 0.223), resolution=(960, 540)))
        self.对战图片元素.append(self.钱袋)
        #
        self.对战恢复按钮 = Template(r"tpl1740116206086.png", record_pos=(0.034, 0.224), resolution=(960, 540))
        self.对战31技能 = Template(r"tpl1740116215897.png", record_pos=(0.198, 0.211), resolution=(960, 540))
        self.对战32技能 = Template(r"tpl1740122028690.png", record_pos=(0.263, 0.111), resolution=(960, 540))
        self.对战33技能 = Template(r"tpl1740122054375.png", record_pos=(0.368, 0.047), resolution=(960, 540))
        self.对战点赞按钮 = Template(r"tpl1740121974421.png", record_pos=(0.332, -0.132), resolution=(960, 540))
        self.对战主动装备 = Template(r"tpl1740122125475.png", record_pos=(0.362, -0.066), resolution=(960, 540))
        self.对战主动技能 = Template(r"tpl1740124404016.png", record_pos=(0.10, 0.22), resolution=(960, 540))
        self.对战买装备左 = Template(r"tpl1740134591195.png", record_pos=(-0.399, -0.056), resolution=(960, 540))
        self.对战买装备右 = Template(r"tpl1740134591195.png", record_pos=(0.399, -0.201), resolution=(960, 540))
        # Template(r"tpl1740134591195.png", record_pos=(-0.394, -0.054), resolution=(960, 540))
        self.友方血条 = []
        self.敌方血条 = []
        self.敌方血条.append(Template(r"tpl1720003668795.png", record_pos=(0.082, -0.195), resolution=(960, 540)))
        self.敌方血条.append(Template(r"tpl1720003679285.png", record_pos=(0.083, -0.193), resolution=(960, 540)))
        self.敌方血条.append(Template(r"tpl1720003823052.png", record_pos=(-0.128, -0.191), resolution=(960, 540)))
        self.友方血条.append(Template(r"tpl1720004138271.png", record_pos=(0.151, -0.121), resolution=(960, 540)))
        self.友方血条.append(Template(r"tpl1720004235372.png", record_pos=(-0.342, -0.051), resolution=(960, 540)))
        self.友方血条.append(Template(r"tpl1720004340139.png", record_pos=(0.007, -0.224), resolution=(960, 540)))
        # 登录关闭按钮
        self.王者登录关闭按钮 = []
        self.王者登录关闭按钮.append(Template(r"tpl1692947351223.png", record_pos=(0.428, -0.205), resolution=(960, 540), threshold=0.9))
        self.王者登录关闭按钮.append(Template(r"tpl1692951432616.png", record_pos=(0.346, -0.207), resolution=(960, 540)))
        self.王者登录关闭按钮.append(Template(r"tpl1719742718808.png", record_pos=(0.394, -0.241), resolution=(960, 540)))
        # 返回图标
        self.返回按钮 = []
        self.返回按钮.append(Template(os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "tpl_back_arrow_new.png"), record_pos=(-0.4693, -0.2594), resolution=(1920, 1080), threshold=0.85))
        self.返回按钮.append(Template(r"tpl1694442171115.png", record_pos=(-0.441, -0.252), resolution=(960, 540)))
        self.返回按钮.append(Template(r"tpl1707399262936.png", record_pos=(-0.478, -0.267), resolution=(960, 540)))
        self.返回按钮.append(Template(r"tpl1694442136196.png", record_pos=(-0.445, -0.251), resolution=(960, 540)))
        self.返回按钮.append(Template(r"tpl1692949580380.png", record_pos=(-0.458, -0.25), resolution=(960, 540), threshold=0.9))
        self.返回按钮.append(Template(r"tpl1707301421376.png", record_pos=(-0.445, -0.253), resolution=(960, 540)))
        # 确定按钮
        # 不同模块的确定按钮位置不同，把record_pos相同的统一替换一下，其他的先不处理了
        self.蓝色确定按钮 = []
        self.蓝色确定按钮.append(Template(r"tpl1693660628972.png", record_pos=(-0.003, 0.118), resolution=(960, 540)))
        self.蓝色确定按钮.append(Template(r"tpl1694441190629.png", record_pos=(0.0, 0.165), resolution=(960, 540)))
        self.蓝色确定按钮.append(Template(r"tpl1694487498294.png", record_pos=(-0.097, 0.24), resolution=(960, 540)))
        #
        self.金色确定按钮 = []
        self.金色确定按钮.append(Template(r"tpl1689666339749.png", record_pos=(0.421, 0.237), resolution=(960, 540)))
        self.金色确定按钮.append(Template(r"tpl1700454987098.png", record_pos=(0.1, 0.117), resolution=(960, 540)))
        self.金色确定按钮.append(Template(r"tpl1694441373245.png", record_pos=(-0.002, 0.116), resolution=(960, 540)))

        # 对战结束的画面
        # 水晶爆炸的胜利失败画面
        self.对战水晶爆炸页面元素 = []
        self.对战水晶爆炸页面元素.append(Template(r"tpl1727237953837.png", record_pos=(-0.008, -0.009), resolution=(960, 540)))  # 失败
        self.对战水晶爆炸页面元素.append(Template(r"tpl1727234712515.png", record_pos=(-0.007, 0.018), resolution=(960, 540)))  # 胜利
        #
        self.MVP结算画面 = []
        # S37更新的团队MVP结算画面
        self.MVP结算画面.append(Template(r"tpl1727231951999.png", record_pos=(0.433, -0.235), resolution=(960, 540)))
        # S38更新的个人MVP结算画面
        # 触摸模式低级MVP
        self.MVP结算画面.append(Template(r"tpl1735099219943.png", record_pos=(0.189, -0.017), resolution=(960, 540)))
        self.MVP结算画面.append(Template(r"tpl1735099226736.png", record_pos=(0.383, -0.016), resolution=(960, 540)))
        self.MVP结算画面.append(Template(r"tpl1735104765902.png", record_pos=(0.19, -0.021), resolution=(960, 540)))
        self.MVP结算画面.append(Template(r"tpl1735104770577.png", record_pos=(0.385, -0.017), resolution=(960, 540)))
        self.MVP结算画面.append(Template(r"tpl1735105627113.png", record_pos=(0.188, -0.014), resolution=(960, 540)))
        # 挂机模式高级MVP等待截图
        #
        self.战绩页面元素 = []
        # 战绩页面, 这两个元素,在娱乐模式中还在使用
        self.战绩页面元素.append(Template(r"tpl1699766285319.png", record_pos=(-0.009, -0.257), resolution=(960, 540)))  # 胜利
        self.战绩页面元素.append(Template(r"tpl1699677826933.png", record_pos=(-0.011, -0.257), resolution=(960, 540)))  # 失败
        for i in self.对战水晶爆炸页面元素:
            self.战绩页面元素.append(i)
        for i in self.MVP结算画面:
            self.战绩页面元素.append(i)
        #
        # 2026-09-13 实测: 团队结算面板上的"返回房间"按钮, 模板已更新(0.988分), 阈值0.9
        self.返回房间按钮 = Template(r"tpl1689667226045.png", record_pos=(0.0771, 0.2281), resolution=(960, 540), threshold=0.9)
        self.房间我知道了 = Template(r"tpl1707519287850.png", record_pos=(-0.006, 0.191), resolution=(960, 540))
        # 这些活动翻页元素一般只显示一次，新的账户每次进入房间都会提示
        self.房间翻页活动元素 = []
        self.房间翻页活动元素.append(Template(r"tpl1707519278270.png", record_pos=(0.014, -0.191), resolution=(960, 540)))
        self.房间翻页活动元素.append(Template(r"tpl1707784321085.png", record_pos=(-0.004, -0.219), resolution=(960, 540)))
        self.房间翻页活动元素.append(Template(r"tpl1707787106337.png", record_pos=(-0.001, -0.22), resolution=(960, 540)))
        self.房间翻页活动元素.append(Template(r"tpl1708654174076.png", record_pos=(-0.001, -0.22), resolution=(960, 540)))
        self.房间翻页活动元素.append(Template(r"tpl1708826597289.png", record_pos=(0.002, -0.219), resolution=(960, 540)))
        self.房间翻页活动元素.append(Template(r"tpl1708829601719.png", record_pos=(0.001, -0.22), resolution=(960, 540)))
        #
        # 头像数据
        self.英雄_海诺 = Template(r"tpl1701750143194.png", record_pos=(-0.36, 0.135), resolution=(960, 540))
        self.英雄_牙 = Template(r"tpl1701436836229.png", record_pos=(0.107, -0.085), resolution=(1136, 640))
        self.英雄_太乙 = Template(r"tpl1690442560069.png", record_pos=(0.11, 0.025), resolution=(960, 540))
        self.英雄_鬼谷子 = Template(r"tpl1701759712161.png", record_pos=(0.203, 0.026), resolution=(1136, 640))
        self.英雄_云中 = Template(r"tpl1701750390892.png", record_pos=(-0.172, 0.24), resolution=(1136, 640))
        self.英雄_八戒 = Template(r"tpl1701573854122.png", record_pos=(0.297, 0.135), resolution=(1136, 640))
        self.参战英雄线路_dict = {}
        self.参战英雄头像_dict = {}
        self.参战英雄线路_dict[0] = Template(r"tpl1689665490071.png", record_pos=(-0.315, -0.257), resolution=(960, 540))
        self.参战英雄头像_dict[0] = self.英雄_八戒
        self.参战英雄线路_dict[1] = Template(r"tpl1689665455905.png", record_pos=(-0.066, -0.256), resolution=(960, 540))
        self.参战英雄头像_dict[1] = self.英雄_海诺
        self.参战英雄线路_dict[2] = Template(r"tpl1689665540773.png", record_pos=(0.06, -0.259), resolution=(960, 540))
        self.参战英雄头像_dict[2] = self.英雄_牙
        self.参战英雄线路_dict[3] = Template(r"tpl1689665577871.png", record_pos=(0.183, -0.26), resolution=(960, 540))
        self.参战英雄头像_dict[3] = self.英雄_鬼谷子
        self.参战英雄线路_dict[4] = Template(r"tpl1686048521443.png", record_pos=(0.06, -0.259), resolution=(960, 540))
        self.参战英雄头像_dict[4] = self.英雄_云中
        self.参战英雄线路_dict[5] = Template(r"tpl1689665577871.png", record_pos=(0.183, -0.26), resolution=(960, 540))
        self.参战英雄头像_dict[5] = self.英雄_太乙
        self.图片更新FILE = os.path.join(CONFIG_DIR, "WZRY.图片更新.txt")
        run_class_command(self=self, command=self.Tool.readfile(self.图片更新FILE))


class wzry_task:
    def __init__(self):
        # 静态资源
        current_dir = os.path.dirname(os.path.abspath(__file__))
        assets_dir = os.path.join(current_dir, 'assets')
        Settings.figdirs.append(assets_dir)
        seen = set()
        Settings.figdirs = [x for x in Settings.figdirs if not (x in seen or seen.add(x))]
        #
        # device
        self.mynode = 0
        self.LINK = Settings.LINK_dict[0]
        #
        # ------------------------------------------------------------------------------
        # deviceOB
        self.移动端 = deviceOB(mynode=0, totalnode=1, LINK=self.LINK)
        # APPOB
        self.设备类型 = self.移动端.设备类型
        self.APPID = "com.tencent.smoba" if "ios" in self.设备类型 else "com.tencent.tmgp.sgame"
        self.APPOB = appOB(APPID=self.APPID, big=True, device=self.移动端)
        # Tool
        # 保存字典，计算参数的文件
        self.dictfile = os.path.join(
            RUNTIME_DIR, f"{self.移动端.设备类型}.var_dict_{self.mynode}.yaml"
        )
        # 预设的分辨率对应的触点文件
        dictreso = os.path.join(assets_dir, f"{max(self.移动端.resolution)}.{min(self.移动端.resolution)}.dict.yaml")
        loaddict = not os.path.exists(self.dictfile) and os.path.exists(dictreso)
        self.Tool = DQWheel(var_dict_file=self.dictfile, mynode=0, totalnode=1)
        if loaddict:
            try:
                TimeECHO(f"检测到本程序第一次运行，且分辨率为{self.移动端.resolution}, 加载预设字典中....")
                self.Tool.var_dict = self.Tool.read_dict(dictreso)
                self.Tool.save_dict(self.Tool.var_dict, self.dictfile)
            except:
                traceback.print_exc()
        # ------------------------------------------------------------------------------
        # DQWheel 框架初始化
        self.项目介绍()
        self.Tool.init_clean()
        #
        # 统一本次运行的PID, 避免两个脚本同时运行出现控制冲突的情况
        self.WZRYPIDFILE = os.path.join(Settings.tmpdir, f".tmp.WZRY.{self.mynode}.PID.txt")
        hour, minu, sec = self.Tool.time_getHMS()
        self.myPID = f"1.{hour}{minu}{sec}"
        self.Tool.touchfile(self.WZRYPIDFILE, content=self.myPID)
        TimeECHO(f"本次运行PID:[{self.myPID}]")
        #
        # ------------------------------------------------------------------------------
        # 对应的控制文件和参数的初始化
        self.触摸对战FILE = os.path.join(CONFIG_DIR, "WZRY.TOUCH.txt")
        # 注入命令的文件
        self.调试文件FILE = os.path.join(RUNTIME_DIR, f"WZRY.{self.mynode}.调试文件.txt")
        self.运行模式FILE = os.path.join(CONFIG_DIR, f"WZRY.{self.mynode}.运行模式.txt")
        self.重新登录FILE = os.path.join(RUNTIME_DIR, f"WZRY.{self.mynode}.重新登录FILE.txt")
        #
        TimeECHO(f"  self.触摸对战FILE      =     {self.触摸对战FILE}")
        TimeECHO(f"  self.调试文件FILE      =     {self.调试文件FILE}")
        TimeECHO(f"  self.运行模式FILE      =     {self.运行模式FILE}")
        TimeECHO(f"  self.重新登录FILE      =     {self.重新登录FILE}")
        TimeECHO(f"  self.Tool.stopfile    =     {self.Tool.stopfile}")
        TimeECHO(f"  self.重新登录FILE      =     {self.重新登录FILE}")
        #
        self.初始化(init=True)
        # 自定义参数可以通过self.设置参数() 插入
        #
    #
    # 从__init_摘过来的一些初始化命令，适用于每天的初始化
    def 初始化(self, init=False):
        # 清空文件
        self.Tool.var_dict["运行参数.青铜段位"] = False
        self.Tool.removefile(self.重新登录FILE)
        # 图片初始化，这里的图片主要是一些图片列表，例如所有的大厅元素
        self.图片 = wzry_figure(Tool=self.Tool)
        分路长度 = len(self.图片.参战英雄线路_dict)
        self.参战英雄线路 = self.图片.参战英雄线路_dict[0]
        self.参战英雄头像 = self.图片.参战英雄头像_dict[0]
        self.备战英雄线路 = self.图片.参战英雄线路_dict[3 % 分路长度]
        self.备战英雄头像 = self.图片.参战英雄头像_dict[3 % 分路长度]
        # 开发测试的参数
        self.WZ新功能 = True    # 测试稳定版代码使用, 适用于赛季初，不同版本账户的功能界面不同时采用
        self.devmode = False if init else self.devmode  # 测试开发版代码时使用
        # 其他参数
        self.选择人机模式 = True  # 是否根据计算参数选择5v5的人机模式，不然就采用上一次的模式
        self.选择英雄 = True    # 是否根据参数选择英雄，不然就选择上一次使用的英雄
        self.自动选择英雄 = True  # 循环选择分路和英雄
        self.刷熟练度英雄 = "云缨"  # 卡片匹配要选的英雄(可在 WZRY.0.运行模式.txt 里覆盖; 卡片库在 assets/hero_<英雄名>.png)
        self.备用英雄 = ""  # 可选: 主英雄连续选择失败时改用的英雄；空字符串表示不设置
        self.本次启动对局数 = 0   # 统计"本次启动脚本跑了第几局"(每次启动从0开始)
        self.本次启动时间 = time.time()
        self._本次已用秒数 = 0.0
        # 人机难度: 1=倔强青铜(默认, 对局最快, 无次数限制) 2=荣耀黄金 3=永恒钻石 4=至尊星耀 5=最终试炼
        # 可在 WZRY.0.运行模式.txt 里写 self.人机难度 = 4 覆盖
        self.人机难度 = 1
        # 脚本正常结束（含“打完本局后停止”）时是否关闭游戏并断开设备。
        # 默认只退出脚本，保留游戏当前画面；可在 GUI 配置区勾选修改。
        self.停止时关闭游戏 = False
        self.对战结束返回房间 = True
        self.内置循环 = False  # 兼容旧参数；当前版本不按时间自动停止
        self._健康系统触发停止 = False  # 检测到强制休息/健康系统后停止脚本，不自动重试
        #
        # 参数列表初始化
        self.对战模式 = "5v5匹配" if init else self.对战模式
        if "运行参数.runstep" in self.Tool.var_dict.keys():
            self.runstep = int(self.Tool.var_dict["运行参数.runstep"])
        else:
            self.runstep = self.Tool.var_dict["运行参数.runstep"] = 0
        self.jinristep = 0
        self.青铜段位 = False
        self.标准模式 = False
        self.触摸对战 = False
        # 备份参数，用于比较计算参数是否发生变化
        self.本循环参数 = wzry_runinfo()
        self.上循环参数 = wzry_runinfo()
        self.构建循环参数(self.本循环参数)
        self.构建循环参数(self.上循环参数)
        #
        # 某些加速模块的初始化
        self.init_timelimit()

    # 在执行非持续对战时, 或者程序初始化时, 需要将一些时间参数进行重置, 避免错误判断

    def init_timelimit(self):
        # 如果已经判断在房间中了,短时间内执行相关函数，不再进行判断
        self.当前界面 = "未知"
        self.当前状态 = "未知"  # ["收尾","对战状态","未知","重新启动","状态检查"] 根据状态, 减少一些界面的判断
        self.Tool.timelimit(timekey="当前界面", init=True)
        self.Tool.timelimit(timekey="账号在线", init=True)
        self.Tool.save_dict(self.Tool.var_dict, self.dictfile)

    # 用不到，当二次开发调用wzry_task时, 可在init后，设置这个设置参数

    def 设置参数(self, **kwargs):
        if not kwargs:
            return
        #
        for key, value in kwargs.items():
            setattr(self, key, value)
        self.构建循环参数(self.本循环参数)

    def 项目介绍(self):
        # 项目介绍信息
        try:
            import version
            last_modified = version.last_modified
        except Exception:
            last_modified = "未知"

        介绍content = [">"*20,
                     "autowzry：单账号 5v5 人机刷英雄熟练度工具。",
                     "核心自动化思路参考 cndaqiang/autowzry 与 airtest-mobileauto，遵循 GPL-3.0。",
                     "本版本为独立维护版本，仅供研究与学习用途。",
                     "若您未获得腾讯授权，请勿将本项目用于腾讯游戏，以免违反协议: https://game.qq.com/contract.shtml",
                     f"当前版本提交时间：{last_modified}",
                     "<"*20
                     ]
        content = "\n\n"
        for i in 介绍content:
            content += i+"\n"
        TimeECHO(content)
        sleep(1)

    # 保存运行信息
    def 构建循环参数(self, runinfo=None):
        if runinfo == None:
            runinfo = wzry_runinfo()
        # 定义要复制的属性列表
        attributes = [
            '对战模式', 'runstep', 'jinristep',
            '青铜段位', '标准模式',
            '触摸对战'
        ]
        # 使用 getattr 和 setattr 循环设置属性
        for attr in attributes:
            setattr(runinfo, attr, getattr(self, attr))

    # 网络优化提示
    def 网络优化(self):
        if exists(Template(r"tpl1693669091002.png", record_pos=(-0.003, -0.015), resolution=(960, 540))):
            TimeECHO("网络优化提示")
            self.Tool.existsTHENtouch(Template(r"tpl1693669117249.png", record_pos=(-0.102, 0.116), resolution=(960, 540)), "下次吧")

    def 存在确定按钮(self):
        确定按钮 = []
        for i in self.图片.蓝色确定按钮:
            确定按钮.append(i)
        for i in self.图片.金色确定按钮:
            确定按钮.append(i)
        确定按钮 = self.Tool.uniq_Template_array(确定按钮)
        存在, 确定按钮 = self.Tool.存在任一张图(确定按钮, "确定按钮")
        if not 存在:
            return False
        else:
            return 确定按钮

    def 点击确定按钮(self):
        确定按钮 = self.存在确定按钮()
        if not 确定按钮:
            return False
        for i in 确定按钮:
            self.Tool.existsTHENtouch(i, f"确定{i}", savepos=False)

    def 点击关闭按钮(self):
        # 这个循环仅作为识别关闭按钮位置的循环
        # 主要用于: self.进入大厅时遇到的复杂的关闭按钮()
        self.图片.王者登录关闭按钮 = self.Tool.uniq_Template_array(self.图片.王者登录关闭按钮)
        存在, self.图片.王者登录关闭按钮 = self.Tool.存在任一张图(self.图片.王者登录关闭按钮, "王者登录关闭按钮")
        if not 存在:
            return
        for idx, i in enumerate(self.图片.王者登录关闭按钮):
            try:
                keyindex = f"王者登陆关闭按钮{os.path.basename(i.filename)}"
            except:
                keyindex = f"王者登陆关闭按钮{idx}"
            pos = exists(i)
            if pos:
                self.Tool.var_dict[keyindex] = pos
                self.Tool.existsTHENtouch(i, keyindex, savepos=True)
            else:
                TimeECHO("未识别到"+keyindex)
        #
        存在, self.图片.王者登录关闭按钮 = self.Tool.存在任一张图(self.图片.王者登录关闭按钮, "王者登录关闭按钮")
        if not 存在:
            return
        #
        for idx, i in enumerate(self.图片.王者登录关闭按钮):
            try:
                keyindex = f"王者登陆关闭按钮{os.path.basename(i.filename)}"
            except:
                keyindex = f"王者登陆关闭按钮{idx}"
            self.Tool.LoopTouch(i, f"王者登录关闭按钮{i}", loop=3, savepos=False)
    #

    def 关闭大厅活动弹窗(self, 屏幕=None):
        """
        关闭当前活动弹窗或旧版更新公告的通用 X。
        使用两套不同时期的 X 图标并尝试多个尺度，避免只适配单一版本；仍只认模板，不盲点坐标。
        """
        import cv2
        屏幕 = self.截图横屏() if 屏幕 is None else 屏幕
        小屏 = self.转960画面(屏幕)
        if 小屏 is None:
            return False
        区域 = (500, 0, 960, 300)
        最佳 = None
        for 模板文件 in ("tpl_popup_close_x.png", "tpl1693446444598.png"):
            模板图 = self.载入模板(模板文件, 960)
            if 模板图 is None:
                continue
            for 比例 in (1.0, 0.9, 1.1):
                if abs(比例 - 1.0) < 0.01:
                    当前模板 = 模板图
                else:
                    当前模板 = cv2.resize(
                        模板图,
                        (
                            max(8, int(模板图.shape[1] * 比例)),
                            max(8, int(模板图.shape[0] * 比例)),
                        ),
                    )
                分, 心 = self.匹配模板(小屏, 当前模板, 区域=区域)
                if 分 >= 0.88 and (最佳 is None or 分 > 最佳[0]):
                    最佳 = (分, 心)
        if 最佳 is None:
            return False
        分, 心960 = 最佳
        h, w = 屏幕.shape[:2]
        心 = (
            int(round(心960[0] * w / 960.0)),
            int(round(心960[1] * h / 540.0)),
        )
        touch(心)
        TimeECHO(f"关闭活动弹窗/更新公告(匹配{分:.2f})")
        sleep(1.5)
        return True
    #

    def 等待登录界面并点击开始(self, timeout=120):
        """冷启动后等待登录页的“开始游戏”按钮，出现后点击一次。"""
        截止 = time.time() + float(timeout)
        上次下载提示 = 0.0
        while time.time() < 截止:
            if getattr(getattr(self, "Tool", None), "stopnow", lambda: False)():
                return False
            屏幕 = self.截图横屏()
            if 屏幕 is not None:
                # 更新公告/活动弹窗先关闭，避免它覆盖登录按钮或导致界面无法操作。
                if self.关闭大厅活动弹窗(屏幕):
                    continue
                找到 = self.静默查找模板(
                    "tpl_login_start_current.png",
                    阈值=0.88,
                    屏幕=屏幕,
                )
                if 找到 is not None:
                    分, 心 = 找到
                    touch(心)
                    TimeECHO(f"检测到登录界面，点击开始游戏(匹配{分:.2f})")
                    sleep(3)
                    return True
                # 兼容真正需要下载更新包的界面：只点击一次“更新”，之后持续等待。
                更新 = self.静默查找模板(
                    "tpl1723551024328.png",
                    阈值=0.86,
                    屏幕=屏幕,
                )
                if 更新 is not None:
                    分, 心 = 更新
                    touch(心)
                    TimeECHO(f"检测到游戏更新按钮，开始更新(匹配{分:.2f})")
                    sleep(5)
                    continue
                下载中 = self.静默查找模板(
                    "tpl1692952266315.png",
                    阈值=0.82,
                    屏幕=屏幕,
                )
                if 下载中 is not None:
                    now = time.time()
                    if now - 上次下载提示 >= 30:
                        TimeECHO("游戏资源更新下载中，继续等待登录界面")
                        上次下载提示 = now
                    截止 = max(截止, now + 60)
            sleep(2)
        TimeECHO(f"等待登录界面超时({timeout}s)")
        return False
    #

    def 当前在大厅(self, 屏幕=None):
        """用稳定的“对战”入口判断当前是否处于可操作大厅。"""
        找到 = self.静默查找模板(
            "tpl_hall_battle_new.png",
            阈值=0.86,
            屏幕=屏幕,
            区域=(200, 280, 620, 500),
        )
        return 找到 is not None
    #

    def 等待大厅与活动弹窗稳定(self, timeout=60, 安静秒=15):
        """
        点击开始游戏后等待进入大厅；连续弹出的活动窗口只要通用 X 命中就关闭，
        直到连续一段时间没有新弹窗且大厅入口持续可见。
        """
        截止 = time.time() + float(timeout)
        已见大厅 = False
        最后变化 = time.time()
        上次诊断 = time.time()
        while time.time() < 截止:
            屏幕 = self.截图横屏()
            if 屏幕 is None:
                sleep(1.5)
                continue
            if self.关闭大厅活动弹窗(屏幕):
                最后变化 = time.time()
                已见大厅 = False
                continue
            if self.当前在大厅(屏幕):
                now = time.time()
                if not 已见大厅:
                    已见大厅 = True
                    最后变化 = now
                    TimeECHO("检测到大厅，等待活动弹窗稳定")
                elif now - 最后变化 >= float(安静秒):
                    TimeECHO("大厅已稳定，可以继续执行")
                    return True
            else:
                已见大厅 = False
                if time.time() - 上次诊断 >= 20:
                    import cv2
                    os.makedirs(os.path.join(RUNTIME_DIR, "cap"), exist_ok=True)
                    路径 = os.path.join(RUNTIME_DIR, "cap", "restart_stuck.png")
                    ok, data = cv2.imencode(".png", 屏幕)
                    if ok:
                        data.tofile(路径)
                        TimeECHO(f"等待大厅未识别到已知画面，调试截图：{路径}")
                    上次诊断 = time.time()
            sleep(1.5)
        TimeECHO(f"等待进入稳定大厅超时({timeout}s)")
        return False
    #

    def 快速登录到大厅(self, 登录超时=120, 大厅超时=60):
        """重启 APP 后的快速登录链路：登录页 → 开始游戏 → 处理活动弹窗 → 稳定大厅。"""
        if not self.等待登录界面并点击开始(登录超时):
            return False
        return self.等待大厅与活动弹窗稳定(大厅超时)
    #

    def 进入大厅时遇到的复杂的关闭按钮(self):
        self.点击关闭按钮()
        sleep(2)
        if self.判断大厅中(acce=False):
            return True
        TimeECHO("未能进入大厅,有可能有新的关闭按钮,继续尝试关闭中")
        for key, value in self.Tool.var_dict.items():
            if "王者登陆关闭按钮" not in key:
                continue
            TimeECHO("尝试touch:"+key)
            touch(value)
            if self.判断大厅中(acce=False):
                return True
        # 避免点多了, 如果有返回就返回一下
        返回图标 = Template(r"tpl1692949580380.png", record_pos=(-0.458, -0.25), resolution=(960, 540), threshold=0.9)
        self.Tool.LoopTouch(返回图标, "返回图标", loop=3, savepos=False)
        return False
        #

    def 进入大厅(self, times=0):
        self.当前界面 = "未知"
        #
        if not self.check_run_status():
            return True
        #
        # 次数上限/时间上限，则重启
        if self.set_timelimit(istep=times, init=times == 0, timelimit=60*5, nstep=10, touch同步=False):
            self.图片 = wzry_figure(Tool=self.Tool)
            # 进不去就重启
            return self.重启并登录(10)
        #
        times = times+1
        TimeECHO(f"{fun_name(2)}.尝试进入大厅{times}")
        #
        if not self.check_run_status():
            return True
        #
        # 检验程序是否启动
        if not self.APPOB.前台APP(0):
            self.重启并登录()
        # 界面识别
        if self.大厅严格判断():
            return True
        else:
            if times == 1:
                # 有时候是软件卡住了
                if not touch((1, 1)):
                    content = f"进入大厅: 无法触摸屏幕"
                    self.创建同步文件(content)
                    return True
        #
        #
        # 下面是各种异常情况的逐一排查
        #
        # 登录页面
        # 这里一定要重启，不然存在登录界面识别错误，误触到别的按钮
        if exists(self.图片.登录界面开始游戏图标) or exists(self.图片.登录界面年龄提示):
            self.重启并登录()
            # 界面识别
            if self.大厅严格判断():
                return True
        # 对战页面
        if times < 2 and self.当前状态 not in ["收尾"]:
            处理对战 = self.触摸对战
            存在, self.图片.战绩页面元素 = self.Tool.存在任一张图(self.图片.战绩页面元素, "对战.战绩页面元素")
            if 存在 or self.quick判断界面() in ["对战中", "战绩页面"]:
                self.判断对战中(处理=处理对战)
                对战结束返回房间 = self.对战结束返回房间
                self.对战结束返回房间 = False
                self.结束人机匹配()
                self.对战结束返回房间 = 对战结束返回房间
        #
        # 房间
        返回图标 = Template(r"tpl1692949580380.png", record_pos=(-0.458, -0.25), resolution=(960, 540), threshold=0.9)
        if times < 2 and self.当前状态 not in ["重新启动"] and self.判断房间中(处理=False):
            self.Tool.LoopTouch(返回图标, "返回图标", loop=3, savepos=False)
            self.点击确定按钮()
            self.Tool.LoopTouch(返回图标, "返回图标", loop=3, savepos=False)
        #
        # 界面识别
        if self.大厅严格判断():
            return True
        #
        # 其他页面
        self.大厅的异常画面处理()
        #
        # 界面识别
        if self.大厅严格判断():
            return True
        #
        return self.进入大厅(times)

    def 登录游戏(self, times=0, 检测到登录界面=False):
        # 调用 self.登录游戏() 之前默认都重启过了
        # 检测到登录界面是指有登录按钮的那个画面, 更新页面不算
        self.当前界面 = "未知"
        #
        if not self.check_run_status():
            return True
        #
        if self.Tool.timelimit(timekey="账号在线", limit=60*60*2, init=False):
            TimeECHO("两小时进不去, 可能是游戏账号退出了, 或者代码不适配了(可以尝试下载最新的代码、手动进入大厅或者房间后再启动本程序)")
            self.Tool.touchfile(self.重新登录FILE)
            return True
        # 次数上限/时间上限，则重启
        if self.set_timelimit(istep=times, init=times == 0, timelimit=60*20, nstep=10, touch同步=True):
            content = f"登录游戏超时退出"
            self.创建同步文件(content)
            self.移动端.重启重连设备(10)
            return True
        #
        if times == 0:
            self.Tool.removefile(self.重新登录FILE)
        #
        times = times+1
        TimeECHO(f"{fun_name(2)}>登录游戏{times}")
        if times > 1 and not 检测到登录界面:
            TimeErr(f"登录游戏:{times}次没有检测到登录界面")
        #
        # 这里是为了避免，卡在游戏界面，定时重启一下
        if times % 4 == 3:
            TimeErr(f"登录游戏:{times}次登录失败,重启设备")
            self.移动端.重启重连设备(10)
            if not self.APPOB.前台APP(2):
                return self.登录游戏(times, False)
            self.Tool.touch_record_pos(record_pos=self.图片.登录界面开始游戏图标.record_pos,
                                       resolution=self.移动端.resolution, keystr=f"{fun_name(1)}.登录界面开始游戏图标")
            检测到登录界面 = True
        #
        if times == 1:
            # 有时候是软件卡住了
            if not touch((1, 1)):
                content = f"登录游戏: 无法触摸屏幕"
                self.创建同步文件(content)
                return True
        #
        # 游戏闪退了
        if not self.APPOB.前台APP(2):
            return self.登录游戏(times, False)
        #
        if exists(self.图片.网络不可用):
            content = "网络不可用,取消登录,需要重启设备"
            self.创建同步文件(content)
            return True
        #
        # 更新公告
        更新公告 = Template(r"tpl1692946575591.png", record_pos=(0.103, -0.235), resolution=(960, 540), threshold=0.9)
        self.Tool.timelimit(timekey="登录游戏>更新公告", limit=60*5, init=True)
        if exists(更新公告):
            检测到登录界面 = False
            for igengxin in np.arange(30):
                if self.Tool.timelimit(timekey="登录游戏>更新公告", limit=60*5, init=False):
                    if not touch((1, 1)):
                        content = f"登录游戏>更新公告: 无法触摸屏幕"
                        self.创建同步文件(content)
                        break
                #
                TimeECHO("更新中%d" % (igengxin))
                关闭更新 = Template(r"tpl1693446444598.png", record_pos=(0.428, -0.205), resolution=(960, 540), threshold=0.9)
                金色确定 = Template(r"tpl1692946738054.png", record_pos=(-0.002, 0.116), resolution=(960, 540), threshold=0.9)
                更新图标 = Template(r"tpl1723551024328.png", record_pos=(0.059, 0.199), resolution=(960, 540))
                if self.Tool.existsTHENtouch(关闭更新, "关闭更新", savepos=False):
                    sleep(10)
                    # 点击关闭按钮后, 若有点击更新图标则点击更新
                    if self.Tool.existsTHENtouch(更新图标, "登录更新图标"):
                        sleep(60*3)
                        self.重启APP_acce()
                        break
                    else:
                        self.Tool.touch_record_pos(record_pos=更新图标.record_pos, resolution=self.移动端.resolution, keystr="更新图标")
                #
                if exists(self.图片.登录界面开始游戏图标):
                    TimeECHO("检测到登录按钮. 更新完成")
                    break
                #
                if exists(Template(r"tpl1692946702006.png", record_pos=(-0.009, -0.014), resolution=(960, 540), threshold=0.9)):
                    TimeECHO("更新完成")
                    if not self.Tool.existsTHENtouch(金色确定, "登录金色确定", savepos=True):
                        self.Tool.touch_record_pos(record_pos=金色确定.record_pos, resolution=self.移动端.resolution, keystr="金色确定")
                    sleep(60)
                    break
                elif not exists(更新公告):
                    TimeECHO("找不到更新公告.break")
                    break
                if exists(Template(r"tpl1692952266315.png", record_pos=(-0.411, 0.266), resolution=(960, 540), threshold=0.9)):
                    TimeECHO("正在下载资源包")
                sleep(60)
                self.点击确定按钮()
        #
        # 登录界面有两个协议: 《用户协议和隐私政策》、《权限列表》、《游戏许可和隐私保护协议》
        用户协议和隐私政策 = Template(r"tpl1735018819008.png", record_pos=(0.004, -0.135), resolution=(960, 540))
        同意协议 = Template(r"tpl1735018827666.png", record_pos=(0.061, 0.078), resolution=(960, 540))
        if exists(用户协议和隐私政策):
            TimeECHO(f"{fun_name(1)}.用户协议和隐私政策")
            检测到登录界面 = True
            self.Tool.existsTHENtouch(同意协议, "同意协议", savepos=True)
        if self.Tool.existsTHENtouch(同意协议, "同意协议", savepos=False):
            检测到登录界面 = True
        #
        权限列表 = Template(r"tpl1735019011072.png", record_pos=(-0.005, -0.158), resolution=(960, 540))
        确定权限 = Template(r"tpl1735019018575.png", record_pos=(-0.005, 0.093), resolution=(960, 540))
        if exists(权限列表):
            TimeECHO(f"{fun_name(1)}.确定权限列表")
            检测到登录界面 = True
            self.Tool.existsTHENtouch(确定权限, "确定权限", savepos=True)
        if self.Tool.existsTHENtouch(确定权限, "确定权限", savepos=False):
            检测到登录界面 = True
        #
        关闭更新 = Template(r"tpl1693446444598.png", record_pos=(0.428, -0.205), resolution=(960, 540), threshold=0.9)
        self.Tool.existsTHENtouch(关闭更新, "关闭更新", savepos=False)
        #
        同意游戏 = Template(r"tpl1692946883784.png", record_pos=(0.092, 0.145), resolution=(960, 540), threshold=0.9)
        游戏许可和隐私保护协议 = Template(r"tpl1692946837840.png", record_pos=(-0.092, -0.166), resolution=(960, 540), threshold=0.9)
        # 这个协议出现，基本上就是账户被退出了
        if exists(游戏许可和隐私保护协议):
            TimeECHO(f"{fun_name(1)}.游戏许可和隐私保护协议")
            检测到登录界面 = True
            self.Tool.existsTHENtouch(同意游戏, "同意游戏", savepos=True)
        #
        if self.Tool.existsTHENtouch(同意游戏, "同意游戏", savepos=False):
            检测到登录界面 = True
        #
        # 点击同意游戏后, 容易发生游戏闪退, 再检查一下
        if not self.APPOB.前台APP(2):
            return self.登录游戏(times, False)
        #
        # 这里是账户被退出的界面，需要重新登录了
        if exists(Template(r"tpl1692946938717.png", record_pos=(-0.108, 0.159), resolution=(960, 540), threshold=0.9)):
            self.Tool.touchfile(self.重新登录FILE)
            #
            self.创建同步文件("需要重新登录")
            #
            return True
        #
        if exists(Template(r"tpl1692951324205.png", record_pos=(0.005, -0.145), resolution=(960, 540))):
            self.Tool.existsTHENtouch(Template(r"tpl1692951358456.png", record_pos=(0.351, -0.175), resolution=(960, 540)), "关闭家长模式")
            sleep(5)
        #
        # 适合王者活动更改登录界面图标时
        if exists(self.图片.登录界面年龄提示):
            检测到登录界面 = True
            self.Tool.touch_record_pos(record_pos=self.图片.登录界面开始游戏图标.record_pos,
                                       resolution=self.移动端.resolution, keystr=f"{fun_name(1)}.登录界面开始游戏图标")
            sleep(10)
            # 登陆后一般会有活动需要关闭
            self.大厅的异常画面处理()
            if self.大厅严格判断():
                return True
        #
        # 点击登陆后有概率.游戏闪退
        if not self.APPOB.前台APP(2):
            return self.登录游戏(times, False)
        #
        if self.Tool.existsTHENtouch(self.图片.登录界面开始游戏图标, "登录界面.开始游戏", savepos=False):
            检测到登录界面 = True
            sleep(10)
            # 模拟器点击登陆后容易闪退
            if not self.APPOB.前台APP(0):
                return self.登录游戏(times, False)
            # 登陆后一般会有活动需要关闭
            self.大厅的异常画面处理()
            if self.大厅严格判断():
                return True
        else:
            # 现在打开可能会放一段视频，这个随意点击也为了让界面换一下
            self.Tool.touch_record_pos(record_pos=(0, 0), resolution=self.移动端.resolution, keystr=f"{fun_name(1)}.屏幕中心")
            sleep(10)
        #
        # 点击登陆后有概率.游戏闪退
        if not self.APPOB.前台APP(2):
            return self.登录游戏(times, False)
        #
        # ..................................................................................
        # 第一次万一已经登录过了
        if not 检测到登录界面 and times > 1:
            return self.登录游戏(times, 检测到登录界面)
        # ..................................................................................
        # 下面是点击登录之后的一些处理
        #
        # 健康系统直接重新同步
        if self.健康系统_常用命令():
            return True
        #
        self.大厅的异常画面处理()
        if self.大厅严格判断():
            return True
        #
        # 进入大厅时遇到的复杂的关闭按钮, 尝试胡乱点击
        self.进入大厅时遇到的复杂的关闭按钮()
        #
        取消 = Template(r"tpl1697785803856.png", record_pos=(-0.099, 0.115), resolution=(960, 540))
        今日不再弹出 = Template(r"tpl1693272038809.png", record_pos=(0.38, 0.215), resolution=(960, 540), threshold=0.9)
        if exists(今日不再弹出):  # 当活动海报太大时，容易识别关闭图标错误，此时采用历史的关闭图标位置
            TimeECHO("今日不再弹出仍在")
            self.Tool.existsTHENtouch(取消, "取消按钮")
            self.进入大厅时遇到的复杂的关闭按钮()
        #
        self.大厅的异常画面处理()
        if self.大厅严格判断():
            return True
        #
        return self.登录游戏(times, 检测到登录界面)

    def 大厅严格判断(self):
        if self.判断大厅中(acce=False, 强制判断更新=True):
            # 有时候卡顿, 这里等待一下
            sleep(5)
            if not self.存在确定按钮():
                存在, self.图片.王者登录关闭按钮 = self.Tool.存在任一张图(self.图片.王者登录关闭按钮, "王者登录关闭按钮")
                if not 存在:
                    return True
        return False

    def 大厅的异常画面处理(self):
        # 把这个单独拿出来, 是因为登录的时候要执行
        # 进入大厅的函数也要执行这些指令
        # 健康系统直接重新同步
        # 没有检测完一个就判断大厅. 是因为判断大厅元素容易出错
        if not self.check_run_status():
            return True
        if self.健康系统_常用命令():
            return True
        #
        # ios 配件提示
        if "ios" in self.移动端.LINK:
            配件不支持 = Template(r"tpl1701523669097.png", record_pos=(-0.001, 0.002), resolution=(1136, 640))
            关闭配件不支持 = Template(r"tpl1701523677678.png", record_pos=(-0.004, 0.051), resolution=(1136, 640))
            if exists(配件不支持):
                self.Tool.existsTHENtouch(关闭配件不支持, "关闭配件不支持")
        #
        # 关闭图标
        存在, self.图片.王者登录关闭按钮 = self.Tool.存在任一张图(self.图片.王者登录关闭按钮, f"{fun_name(1)}.{fun_name(2)}关闭按钮", savepos=True)
        if 存在:
            self.Tool.existsTHENtouch(self.图片.王者登录关闭按钮[0], f"{fun_name(1)}.{fun_name(2)}关闭按钮", savepos=True)
            self.Tool.LoopTouch(self.图片.王者登录关闭按钮[0], "关闭按钮", loop=3, savepos=False)
        # 返回图标
        存在, self.图片.返回按钮 = self.Tool.存在任一张图(self.图片.返回按钮, f"{fun_name(1)}.{fun_name(2)}返回按钮", savepos=True)
        if 存在:
            self.Tool.existsTHENtouch(self.图片.返回按钮[0], f"{fun_name(1)}.{fun_name(2)}返回按钮", savepos=True)
            self.Tool.LoopTouch(self.图片.返回按钮[0], "返回按钮", loop=3, savepos=False)
        # 确定图标
        self.点击确定按钮()
        #
        if exists(Template(r"tpl1693886922690.png", record_pos=(-0.005, 0.114), resolution=(960, 540))):
            self.Tool.existsTHENtouch(Template(r"tpl1693886962076.png", record_pos=(0.097, 0.115), resolution=(960, 540)), "确定按钮")
        if not self.check_run_status():
            return True
        self.点击关闭按钮()
        self.网络优化()
        # 各种异常，异常图标,比如网速不佳、画面设置、
        self.Tool.existsTHENtouch(Template(r"tpl1692951507865.png", record_pos=(-0.106, 0.12), resolution=(960, 540), threshold=0.9), "关闭画面设置")
        # 更新资源
        WIFI更新资源 = Template(r"tpl1694357134235.png", record_pos=(-0.004, -0.019), resolution=(960, 540))
        if exists(WIFI更新资源):
            self.Tool.existsTHENtouch(Template(r"tpl1694357142735.png", record_pos=(-0.097, 0.116), resolution=(960, 540)))
        动态下载资源 = Template(r"tpl1697785792245.png", record_pos=(-0.004, -0.009), resolution=(960, 540))
        取消 = Template(r"tpl1697785803856.png", record_pos=(-0.099, 0.115), resolution=(960, 540))
        if exists(动态下载资源):
            self.Tool.existsTHENtouch(取消, "取消按钮")
        self.Tool.existsTHENtouch(取消, "取消按钮")
        #
        # 更新图形显示设置
        显示设置 = Template(r"tpl1694359268612.png", record_pos=(-0.002, 0.12), resolution=(960, 540))
        if exists(显示设置):
            self.Tool.existsTHENtouch(Template(r"tpl1694359275922.png", record_pos=(-0.113, 0.124), resolution=(960, 540)))
        #
        if not self.check_run_status():
            return True
        # 邀请
        if exists(Template(r"tpl1692951548745.png", record_pos=(0.005, 0.084), resolution=(960, 540))):
            关闭邀请 = Template(r"tpl1692951558377.png", record_pos=(0.253, -0.147), resolution=(960, 540), threshold=0.9)
            self.Tool.LoopTouch(关闭邀请, "关闭邀请", loop=5, savepos=False)
        # 老账号的友情提示
        if exists(Template(r"tpl1707377651759.png", record_pos=(-0.282, -0.032), resolution=(960, 540))):
            关闭邀请 = Template(r"tpl1707377671958.png", record_pos=(0.453, -0.205), resolution=(960, 540))
            self.Tool.LoopTouch(关闭邀请, "关闭友情对战推荐", loop=5, savepos=False)
        #
        回归礼物 = Template(r"tpl1699607355777.png", resolution=(1136, 640))
        if exists(回归礼物):
            self.Tool.existsTHENtouch(Template(r"tpl1699607371836.png", resolution=(1136, 640)))
        回归挑战 = Template(r"tpl1699680234401.png", record_pos=(0.314, 0.12), resolution=(1136, 640))
        self.Tool.existsTHENtouch(回归挑战, "不进行回归挑战")

    def 单人进入人机匹配房间(self, times=0):
        if not self.check_run_status():
            return True
        #
        # 务必保证 times == 0 时, 要么在大厅, 要么在房间
        if times == 0:
            if self.当前界面 not in ["大厅中"]:  # 有可能已经是大厅了, 减少判断缩短时间
                if self.判断房间中(处理=False):  # 这是用户手动进入房间的情况
                    # 房间里的难度是游戏记住的, 如果和 WZRY.0.运行模式.txt 里的 self.人机难度 不一致,
                    # 就退到大厅重新走一遍"选模式/选难度"流程, 否则直接用房间里的设置开匹配
                    目标难度 = int(getattr(self, "人机难度", 1))
                    上次难度 = self.Tool.var_dict.get("运行参数.上次人机难度", None)
                    if 上次难度 is not None and int(上次难度) == 目标难度:
                        return True
                    TimeECHO(f"房间难度({上次难度})与配置的人机难度({目标难度})不一致, 退出房间重新选择")
                    self.进入大厅()
        else:
            self.进入大厅()
        if not self.check_run_status():
            return True
        # ... 状态检查和重置
        TimeECHO(f"进入5v5人机房间{times}")
        #
        if self.set_timelimit(istep=times, init=times == 0, timelimit=60*10, nstep=10, touch同步=True):
            return True
        #
        times = times+1
        #
        if not self.Tool.existsTHENtouch(self.图片.大厅对战图标, "大厅对战", savepos=True):
            return self.单人进入人机匹配房间(times)
        #

        匹配图标 = self.图片.进入5v5匹配
        匹配tag = "5v5王者峡谷"

        sleep(5)  # 点击之后要等待,有的模拟器速度太慢
        if not self.Tool.existsTHENtouch(匹配图标, 匹配tag, savepos=True):
            return self.单人进入人机匹配房间(times)
        #
        sleep(5)  # 点击之后要等待,有的模拟器速度太慢
        pos = exists(匹配图标)
        if pos:
            TimeECHO(f"检测到 {匹配tag}. 历史位置有误, 更新中")
            self.Tool.var_dict[匹配tag] = pos
            self.Tool.existsTHENtouch(匹配图标, 匹配tag, savepos=True)
            sleep(5)  # 点击之后要等待,有的模拟器速度太慢
        #
        if not self.Tool.existsTHENtouch(self.图片.进入人机匹配, "进入人机匹配", savepos=False):
            TimeECHO("未识别到人机入口, .... 强行点击人机坐标")
            self.Tool.touch_record_pos(record_pos=self.图片.进入人机匹配.record_pos, resolution=self.移动端.resolution, keystr="S41人机入口")
        sleep(10)
        if not exists(self.图片.人机模式界面):
            TimeErr("找不到人机模式界面")
            #
            if times > 2:
                TimeErr("删除字典,重新进入")
                for delstr in list(set(self.Tool.var_dict.keys()) & set(["大厅对战", 匹配tag])):
                    del self.Tool.var_dict[delstr]
            #
            # 返回按钮
            返回 = Template(r"tpl1694442171115.png", record_pos=(-0.441, -0.252), resolution=(960, 540))
            self.Tool.LoopTouch(返回, "返回")
            #
            return self.单人进入人机匹配房间(times)
        sleep(2)
        #
        模式key = "标准模式" if self.标准模式 else "快速模式"
        段位key = "青铜段位" if self.青铜段位 else "星耀段位"
        if self.选择人机模式:
            TimeECHO("选择对战模式")
            匹配模式 = self.图片.人机标准模式 if self.标准模式 else self.图片.人机快速模式
            # 难度图标由 self.人机难度(1~5)决定
            段位图标 = self.图片.人机难度图标.get(int(getattr(self, "人机难度", 1)), self.图片.人机青铜段位)
            sleep(5)  # 点击之后要等待,有的模拟器速度太慢
            if not self.Tool.existsTHENtouch(匹配模式, f"匹配模式.{模式key}", savepos=True):
                TimeECHO(f"未匹配到{模式key}按钮，按当前界面坐标点击")
                self.Tool.touch_record_pos(匹配模式.record_pos, self.移动端.resolution, f"{模式key}兜底")
                sleep(2)
            sleep(5)  # 点击之后要等待,有的模拟器速度太慢
            if not self.Tool.existsTHENtouch(段位图标, f"段位图标.{段位key}", savepos=True):
                TimeECHO(f"未匹配到{段位key}图标，按当前界面坐标点击")
                self.Tool.touch_record_pos(段位图标.record_pos, self.移动端.resolution, f"{段位key}兜底")
                sleep(2)
            # 记住这次用的难度, 下次如果配置变了可以自动重新选择
            self.Tool.var_dict["运行参数.上次人机难度"] = int(getattr(self, "人机难度", 1))
        #
        sleep(5)  # 点击之后要等待,有的模拟器速度太慢
        if not self.Tool.existsTHENtouch(self.图片.人机开始练习, "人机开始练习"):
            if times > 2:
                TimeECHO("没有检测到[人机开始练习]")
                for delstr in list(set(self.Tool.var_dict.keys()) & set([f"匹配模式.{模式key}", f"段位图标.{段位key}"])):
                    del self.Tool.var_dict[delstr]
            TimeECHO("按当前界面坐标点击[人机开始练习]")
            self.Tool.touch_record_pos(self.图片.人机开始练习.record_pos, self.移动端.resolution, "人机开始练习兜底")
        sleep(5)
        #
        if self.判断房间中(处理=True):
            return True
        #
        禁赛提示 = Template(r"tpl1700128026288.png", record_pos=(-0.002, 0.115), resolution=(960, 540))
        if exists(禁赛提示):
            content = "禁赛提示无法进行匹配"
            return self.创建同步文件(content)
        #
        确定按钮 = Template(r"tpl1689667950453.png", record_pos=(-0.001, 0.111), resolution=(960, 540))
        while self.Tool.existsTHENtouch(确定按钮, "不匹配被禁赛的确定按钮"):
            sleep(20)
            if self.Tool.existsTHENtouch(self.图片.人机开始练习, "人机开始练习"):
                sleep(10)
            # 信誉分很低时，这里会被禁数十小时，此时不适合继续等待下去了
            if self.set_timelimit(istep=times, init=False, timelimit=60*10, nstep=10):
                self.创建同步文件("不匹配被禁赛")
                return True
            if not self.check_run_status():
                return True
        #
        if self.判断房间中(处理=True):
            return True
        #
        if not self.青铜段位:  # 其他段位有次数限制
            if self.Tool.LoopTouch(self.图片.人机开始练习, "开始练习", loop=3):
                TimeECHO("高阶段位已达上限,采用青铜模式")
                self.青铜段位 = True
                self.人机难度 = 1
                self.选择人机模式 = True
                模式key = "标准模式" if self.标准模式 else "快速模式"
                段位key = "青铜段位" if self.青铜段位 else "星耀段位"
                匹配模式 = self.图片.人机标准模式 if self.标准模式 else self.图片.人机快速模式
                段位图标 = self.图片.人机难度图标.get(int(getattr(self, "人机难度", 1)), self.图片.人机青铜段位)
                self.Tool.var_dict["运行参数.青铜段位"] = True
                # 切换青铜段位, 上面进行了:匹配模式、段位图标、模式key、段位key的重置
                sleep(5)  # 点击之后要等待,有的模拟器速度太慢
                self.Tool.existsTHENtouch(匹配模式, f"匹配模式.{模式key}", savepos=True)
                sleep(5)  # 点击之后要等待,有的模拟器速度太慢
                self.Tool.existsTHENtouch(段位图标, f"段位图标.{段位key}", savepos=True)
                self.Tool.existsTHENtouch(self.图片.人机开始练习, "人机开始练习")
        #
        if self.判断房间中(处理=True):
            return True
        #
        return self.单人进入人机匹配房间(times)

    def 进入人机匹配房间(self):
        if not self.check_run_status():
            return True
        TimeECHO("进入人机匹配房间")
        return self.单人进入人机匹配房间()

    def 截图横屏(self):
        """取一张横屏截图(numpy数组), 供 cv2 模板匹配/颜色判断使用"""
        import cv2
        screen = G.DEVICE.snapshot()
        if screen is None or not hasattr(screen, "shape"):
            return None
        if screen.shape[0] > screen.shape[1]:  # 竖屏(正常情况下RUN()里的补丁已转横屏)
            screen = cv2.rotate(screen, cv2.ROTATE_90_CLOCKWISE)
        return screen
    #

    def 转960画面(self, 屏幕):
        """把截图统一缩放到 960x540；模板库和坐标参数都以这个尺寸为基准。"""
        import cv2
        if 屏幕 is None or not hasattr(屏幕, "shape"):
            return None
        if 屏幕.shape[1] == 960 and 屏幕.shape[0] == 540:
            return 屏幕
        return cv2.resize(屏幕, (960, 540), interpolation=cv2.INTER_AREA)
    #

    def 匹配模板(self, 屏幕, 模板图, 区域=None):
        """在屏幕(的指定区域)里找模板图, 返回 (最高分, 中心坐标)。用 cv2 单次匹配, 很快"""
        import cv2
        x0, y0 = 0, 0
        待匹配 = 屏幕
        if 区域 is not None:
            x0, y0, x1, y1 = 区域
            待匹配 = 屏幕[y0:y1, x0:x1]
        if 待匹配.size == 0 or 模板图.shape[0] > 待匹配.shape[0] or 模板图.shape[1] > 待匹配.shape[1]:
            return 0.0, (0, 0)
        结果 = cv2.matchTemplate(待匹配, 模板图, cv2.TM_CCOEFF_NORMED)
        _, 最高分, _, 位置 = cv2.minMaxLoc(结果)
        中心 = (x0 + 位置[0] + 模板图.shape[1] // 2, y0 + 位置[1] + 模板图.shape[0] // 2)
        return float(最高分), 中心
    #

    def 载入模板(self, 模板文件, 屏幕宽):
        """
        载入模板并缩放到当前屏幕尺寸。
        assets/ 里的模板是按 960x540 录制的半尺寸图, airtest 在 1920x1080 下会放大2倍再匹配,
        这里按同样的比例自己缩放(cv2 匹配比 airtest 的4种算法快得多, 选英雄只有20秒倒计时)。
        注意: 用 imdecode 读文件, 因为 OpenCV 的 imread 不支持中文路径(英雄卡片库文件名是中文英雄名)
        """
        import cv2
        路径 = 模板文件
        if not os.path.isabs(路径):
            路径 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", 路径)
        if not os.path.isfile(路径):
            return None
        import numpy as np
        图 = cv2.imdecode(np.fromfile(路径, dtype=np.uint8), cv2.IMREAD_COLOR)
        if 图 is None:
            return None
        缩放 = 屏幕宽 / 960.0
        if abs(缩放 - 1.0) > 0.01:
            图 = cv2.resize(图, (max(2, int(round(图.shape[1] * 缩放))), max(2, int(round(图.shape[0] * 缩放)))))
        return 图
    #

    def 静默查找模板(self, 模板或文件, 阈值=0.84, 屏幕=None, 区域=None):
        """
        在 960x540 基准画面上找模板；没找到时不输出任何 NotFound 日志。
        找到返回 (分数, 实际屏幕像素坐标)，没找到返回 None。
        """
        屏幕 = self.截图横屏() if 屏幕 is None else 屏幕
        小屏 = self.转960画面(屏幕)
        if 小屏 is None:
            return None
        模板文件 = getattr(模板或文件, "filename", 模板或文件)
        图 = self.载入模板(模板文件, 960)
        if 图 is None:
            return None
        分, 心 = self.匹配模板(小屏, 图, 区域=区域)
        if 分 < float(阈值):
            return None
        h, w = 屏幕.shape[:2]
        实际心 = (
            int(round(心[0] * w / 960.0)),
            int(round(心[1] * h / 540.0)),
        )
        return 分, 实际心
    #

    def 静默点击模板(self, 模板或文件, 名称, 阈值=0.84, 屏幕=None):
        """只有模板确实出现才点击并记一条日志；普通画面不产生旧版 NotFound 噪声。"""
        找到 = self.静默查找模板(模板或文件, 阈值=阈值, 屏幕=屏幕)
        if 找到 is None:
            return False
        分, 心 = 找到
        touch(心)
        TimeECHO(f"检测到{名称}(匹配{分:.2f})，已点击")
        return True
    #

    def 判断英雄已选中(self, 屏幕=None):
        """
        判断选英雄界面是否已经选中英雄(用于点击后校验)
        依据: 右下角只有已选中英雄后才会出现金色的"确定"按钮。
        先用模板匹配判断，失败再用按钮区域是否呈金色兜底。
        """
        try:
            screen = self.截图横屏() if 屏幕 is None else 屏幕
            小屏 = self.转960画面(screen)
            if 小屏 is None:
                return False
            图 = self.载入模板("tpl1689666339749.png", 960)
            if 图 is not None:
                分, _ = self.匹配模板(小屏, 图, 区域=(810, 455, 960, 540))
                if 分 >= 0.80:
                    return True
            # 兜底必须判断“金色”：未选中按钮其实是高饱和的蓝灰色，不能只看饱和度。
            roi = 小屏[468:530, 825:955]
            if roi.size == 0:
                return False
            b, g, r = [float(v) for v in roi.mean(axis=(0, 1))]
            return (图 is not None and 分 >= 0.62 and r > b + 30 and r > g + 15)
        except Exception as e:
            TimeECHO(f"判断英雄是否已选中出错: {e}")
            return False
    #

    def 选择英雄_坐标网格(self, 允许备用英雄=True):
        """
        老的选英雄方式(坐标网格): 依赖 设置英雄字典() 算出的"参战英雄线路/头像"坐标。
        保留作兜底 —— 卡片匹配失败时使用。
        """
        self.Tool.existsTHENtouch(self.参战英雄线路, "参战英雄线路", savepos=True)
        sleep(5)
        # 这里是用savepos的好处就是那个英雄的熟练度低点哪个英雄
        self.Tool.existsTHENtouch(self.参战英雄头像, "参战英雄头像", savepos=True)
        sleep(1)
        # 点到"变灰"的英雄(推荐分路被真人队友抢了)会弹"调整分路": 换一条分路再选一次
        if self.处理分路冲突弹窗():
            TimeECHO("坐标兜底也遇到分路冲突, 已换分路, 重选一次")
            sleep(0.8)
            self.Tool.existsTHENtouch(self.参战英雄头像, "参战英雄头像", savepos=True)
            sleep(1)
            if self.处理分路冲突弹窗():
                TimeECHO("换分路后仍冲突, 改用备用英雄")
                if 允许备用英雄 and self.选择备用英雄():
                    return True
        # 分路重复.png
        if exists(Template(r"tpl1689668119154.png", record_pos=(0.0, -0.156), resolution=(960, 540))):
            TimeECHO("分路冲突，切换英雄")
            # 分路重复取消按钮.png
            if self.Tool.existsTHENtouch(Template(r"tpl1689668138416.png", record_pos=(-0.095, 0.191), resolution=(960, 540)), "冲突取消英雄", savepos=False):
                # 选择备选英雄
                self.Tool.existsTHENtouch(self.备战英雄线路, "备战英雄线路", savepos=True)
                self.Tool.existsTHENtouch(self.备战英雄头像, "备战英雄头像", savepos=True)
        return bool(self.判断英雄已选中())
    #

    def 英雄卡片文件(self, 英雄名):
        """按英雄名找卡片模板文件: assets/hero_<英雄名>.png (英雄卡片库里的完整卡片图)"""
        assets_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
        for 名字 in (f"hero_{英雄名}.png", f"tpl_hero_{英雄名}.png", f"hero_{英雄名}.PNG"):
            if os.path.isfile(os.path.join(assets_dir, 名字)):
                return 名字
        return None
    #

    def 卡片变灰了吗(self, 屏幕, 中心, 模板图):
        """
        判断匹配到的卡片是不是"变灰(不可选)"状态。
        场景: 匹配到真人玩家抢了同一个分路时, 该分路英雄头像会变灰, 点到会弹"调整分路"。
        判定: 取匹配到的区域, 和模板比"饱和度", 明显偏低就是变灰了。
        """
        try:
            import cv2
            if isinstance(模板图, tuple):
                模板图 = 模板图[1]
            h, w = 模板图.shape[:2]
            x0, y0 = int(中心[0] - w / 2), int(中心[1] - h / 2)
            区域 = 屏幕[max(0, y0):y0 + h, max(0, x0):x0 + w]
            if 区域.shape[:2] != 模板图.shape[:2]:
                return False
            区饱和度 = float(cv2.cvtColor(区域, cv2.COLOR_BGR2HSV)[:, :, 1].mean())
            模饱和度 = float(cv2.cvtColor(模板图, cv2.COLOR_BGR2HSV)[:, :, 1].mean())
            if 模饱和度 <= 1:
                return False
            变灰 = 区饱和度 < 模饱和度 * 0.6
            if 变灰:
                TimeECHO(f"卡片颜色检查: 区域饱和度{区饱和度:.0f} / 模板饱和度{模饱和度:.0f} -> 变灰")
            return 变灰
        except Exception as e:
            TimeECHO(f"判断卡片是否变灰出错(按未变灰处理): {e}")
            return False
    #

    # ---- "调整分路"弹窗(该英雄推荐分路已重复)的几何参数 --------------------------------
    # 依据: 用户提供的弹窗截图(849x478, 由 1920x1080 等比缩小), 换算到 960x540 逻辑坐标量得。
    # 弹窗位置固定(居中), 所以各控件相对位置是常数(都在 960x540 逻辑坐标下)。
    # 单位都是像素/占比, 运行时按 实际屏宽/960 缩放。
    分路弹窗_标题模板 = "tpl_lane_popup_title.png"       # 只截标题，不受下面哪一行被勾选影响
    分路弹窗_标题阈值 = 0.78
    分路弹窗_标题标称左上 = (230.0, 89.0)                # 960x540 下标题左上角
    分路弹窗_标题到面板 = (108.0, 44.0)                  # 标题左上 -> 面板左上
    分路弹窗_面板模板 = "tpl_popup_panel.png"       # 整块弹窗面板(960x540 基准)
    分路弹窗_面板阈值 = 0.60                        # 面板匹配分数阈值(真弹窗 0.99, 实机截图最高 0.26)
    分路弹窗_面板左上 = (122.1, 45.2)               # 面板左上角标称位置(960基准), 用来校验匹配位置
    分路弹窗_面板容差 = 80                          # 匹配到的左上角允许偏离标称位置多少(960逻辑px)
    分路弹窗_面板到确认 = (447.8, 409.5)            # 面板左上角 -> "确认"按钮中心 的偏移
    分路弹窗_分路行中心 = (190.0, 242.0, 294.0, 347.0, 398.0)   # 5 条分路复选框中心 y(960基准)
    分路弹窗_分路名 = ("对抗", "打野", "中路", "游走", "发育")
    分路弹窗_确认中心 = (569.9, 454.7)  # "确认"按钮中心
    分路弹窗_复选框中心x = 568.0       # 5 个复选框中心 x(960基准)
    分路弹窗_复选框横偏 = -2.3         # 分路行复选框中心 相对"确认"按钮中心的横向偏移
    分路弹窗_取消横偏 = -178.6         # "取消"按钮中心 相对"确认"按钮中心的横向偏移

    def 找分路冲突弹窗(self, 屏幕=None):
        """
        找"调整分路"弹窗(标题: 该英雄推荐分路已重复, 请重新选择分路)。
        找到返回 (诊断信息, (确认按钮中心x, 确认按钮中心y)) —— 坐标是实际屏幕像素; 没找到返回 None。

        做法: 用 assets/tpl_popup_panel.png(整块弹窗面板)做模板匹配, 但**先把屏幕降到 960x540**。
        为什么必须降到 960x540:
          模板只能拿用户发的小截图(849x478, 真屏的 0.44 倍)裁出来, 放大到 1080p 是"糊"的,
          而真屏渲染是"锐"的, 两边对不上 —— 实测直接在 1080p 上匹配, 结算界面也能到 0.67, 会误判。
          双方都降到 960x540 再比, 就分得很干净: 真弹窗 0.99; 251 张实机截图
          (选英雄 / 对局 / 结算 / 大厅) 最高只有 0.26。
        最后再校验一次匹配位置: 弹窗居中、位置固定, 偏离标称位置太多就当没找到,
        免得别的东西凑巧像, 在选英雄界面乱点(点到英雄网格就是选错英雄)。
        """
        屏幕 = self.截图横屏() if 屏幕 is None else 屏幕
        小屏 = self.转960画面(屏幕)
        if 小屏 is None:
            return None
        缩放x = 屏幕.shape[1] / 960.0
        缩放y = 屏幕.shape[0] / 540.0

        # 首选只匹配弹窗标题：不会因为勾选项/当前分路变化而掉分。
        标题图 = self.载入模板(self.分路弹窗_标题模板, 960)
        if 标题图 is not None:
            分, 心 = self.匹配模板(小屏, 标题图)
            左 = 心[0] - 标题图.shape[1] / 2.0
            上 = 心[1] - 标题图.shape[0] / 2.0
            标称左, 标称上 = self.分路弹窗_标题标称左上
            if 分 >= self.分路弹窗_标题阈值 and abs(左 - 标称左) <= 70 and abs(上 - 标称上) <= 50:
                面板左 = 左 - self.分路弹窗_标题到面板[0]
                面板上 = 上 - self.分路弹窗_标题到面板[1]
                确认心 = (
                    int(round((面板左 + self.分路弹窗_面板到确认[0]) * 缩放x)),
                    int(round((面板上 + self.分路弹窗_面板到确认[1]) * 缩放y)),
                )
                return f"标题匹配{分:.2f}", 确认心

        # 兼容旧资源：标题模板缺失时仍用整块面板模板识别。
        图 = self.载入模板(self.分路弹窗_面板模板, 960)
        if 图 is None:
            return None
        分, 心 = self.匹配模板(小屏, 图)
        if 分 < self.分路弹窗_面板阈值:
            return None
        左 = 心[0] - 图.shape[1] / 2.0
        上 = 心[1] - 图.shape[0] / 2.0
        if (abs(左 - self.分路弹窗_面板左上[0]) > self.分路弹窗_面板容差
                or abs(上 - self.分路弹窗_面板左上[1]) > self.分路弹窗_面板容差):
            TimeECHO(f"弹窗模板匹配{分:.2f}但落点不对(左上({左:.0f},{上:.0f})), 当没找到")
            return None
        确认心 = (
            int(round((左 + self.分路弹窗_面板到确认[0]) * 缩放x)),
            int(round((上 + self.分路弹窗_面板到确认[1]) * 缩放y)),
        )
        return f"面板匹配{分:.2f}", 确认心
    #

    def 识别分路弹窗选项(self, 屏幕=None, 确认心=None):
        """识别弹窗 5 条分路各自是 已选 / 可勾选 / 不可用，并返回实际点击坐标。"""
        屏幕 = self.截图横屏() if 屏幕 is None else 屏幕
        小屏 = self.转960画面(屏幕)
        if 小屏 is None:
            return []
        缩放x = 屏幕.shape[1] / 960.0
        缩放y = 屏幕.shape[0] / 540.0
        基准确认 = self.分路弹窗_确认中心
        if 确认心 is None:
            确认960 = 基准确认
        else:
            确认960 = (确认心[0] / 缩放x, 确认心[1] / 缩放y)
        横偏 = 确认960[0] - 基准确认[0]
        纵偏 = 确认960[1] - 基准确认[1]
        x = self.分路弹窗_复选框中心x + 横偏
        选项 = []
        for i, (分路, 标称y) in enumerate(zip(self.分路弹窗_分路名, self.分路弹窗_分路行中心)):
            y = 标称y + 纵偏
            x0, y0 = max(0, int(round(x - 10))), max(0, int(round(y - 10)))
            区域 = 小屏[y0:y0 + 20, x0:x0 + 20]
            if 区域.size == 0:
                状态 = "不可用"
            else:
                均色 = 区域.mean(axis=(0, 1))
                b, g, r = [float(v) for v in 均色]
                平均亮度 = float(区域.mean())
                最大亮度 = int(区域.max())
                if 最大亮度 >= 185 and b > r + 45:
                    状态 = "已选"
                elif 平均亮度 <= 75 and 最大亮度 < 115:
                    状态 = "可勾选"
                else:
                    状态 = "不可用"
            选项.append({
                "序号": i,
                "分路": 分路,
                "状态": 状态,
                "点击": (
                    int(round(x * 缩放x)),
                    int(round(y * 缩放y)),
                ),
            })
        return 选项
    #

    def 处理分路冲突弹窗(self, 最多换分路=4, 已尝试分路=None):
        """
        处理"调整分路"弹窗, 返回 True 表示弹窗已经被关掉(可以重新选英雄了)。

        为什么需要它: 真人队友抢了英雄的推荐分路时, 那条分路的英雄头像会变灰,
          但**变灰的英雄其实还是能选的** —— 点下去会弹这个"调整分路"弹窗,
          必须先换一条分路并确认, 才能选这个英雄。
        实测流程(用户手测): 点变灰英雄 -> 弹窗 -> 换分路+确认 -> 退回"未选英雄"界面
                          -> 再点一次英雄 -> 再走一遍换分路 -> 才真正选上。
          所以调用方要配合"点了没选上就重来一轮"的循环(见 选择英雄_卡片匹配)。

        新做法:
          1) 只从画面上识别真正“可勾选”的空缺行，跳过蓝色高亮的当前/重复分路；
          2) 若已有一条勾好，直接确认；否则点一个空缺行并重新识别，确认勾选生效后再点确认；
          3) 已尝试的分路记入集合，第二轮不会重复点同一行。
        每轮都重新定位弹窗，避免弹窗已关闭时点到下面的英雄列表。
        """
        if 已尝试分路 is None:
            本轮已试 = set()
        else:
            本轮已试 = 已尝试分路
        r = self.找分路冲突弹窗()
        if r is None:
            return False
        说明, 确认心 = r
        当前屏幕 = self.截图横屏()
        选项 = self.识别分路弹窗选项(当前屏幕, 确认心)
        已选 = [项 for 项 in 选项 if 项["状态"] == "已选"]
        TimeECHO(
            f"检测到'调整分路'弹窗({说明})；分路状态："
            + "，".join(f"{项['分路']}={项['状态']}" for 项 in 选项)
        )

        # 常见情况：系统已自动勾好一个空缺分路，直接确认即可，不再浪费时间盲点。
        if 已选:
            选择 = 已选[0]["分路"]
            touch(确认心)
            sleep(0.9)
            if self.找分路冲突弹窗() is None:
                本轮已试.add(选择)
                TimeECHO(f"已确认分路[{选择}]")
                return True

        候选 = [
            项 for 项 in 选项
            if 项["状态"] == "可勾选" and 项["分路"] not in 本轮已试
        ]
        for 项 in 候选[:max(1, int(最多换分路))]:
            分路 = 项["分路"]
            TimeECHO(f"勾选空缺分路[{分路}]")
            touch(项["点击"])
            sleep(0.35)
            新弹窗 = self.找分路冲突弹窗()
            if 新弹窗 is None:
                # 极少数版本勾选后会直接关闭弹窗。
                本轮已试.add(分路)
                TimeECHO(f"分路[{分路}]已生效")
                return True
            _, 新确认心 = 新弹窗
            新选项 = self.识别分路弹窗选项(self.截图横屏(), 新确认心)
            已生效 = any(
                新项["分路"] == 分路 and 新项["状态"] == "已选"
                for 新项 in 新选项
            )
            if not 已生效:
                TimeECHO(f"分路[{分路}]未能勾选，继续尝试其他空缺分路")
                continue
            touch(新确认心)
            sleep(0.9)
            if self.找分路冲突弹窗() is None:
                本轮已试.add(分路)
                TimeECHO(f"已选择空闲分路[{分路}]并确认")
                return True

        # 最后再尝试一次直接确认（兼容“已选但视觉分类没识别出来”的版本）。
        if self.找分路冲突弹窗() is not None:
            touch(确认心)
            sleep(0.8)
            if self.找分路冲突弹窗() is None:
                TimeECHO("分路弹窗已关闭")
                return True

        TimeECHO("未能切换可用分路，点'取消'关闭弹窗，避免遮住英雄列表")
        r = self.找分路冲突弹窗()
        if r is None:
            return True
        _, 确认心 = r
        缩放x = self.移动端.resolution[0] / 960.0
        取消心 = (int(确认心[0] + self.分路弹窗_取消横偏 * 缩放x), int(确认心[1]))
        touch(取消心)
        sleep(0.8)
        return self.找分路冲突弹窗() is None
    #

    def 选择备用英雄(self, 剩余秒数=None, 最多重试=2, 排序已切换=False):
        """
        目标英雄选不上时，改用配置中的备用英雄。
        备用英雄同样走卡片匹配和分路冲突处理；未配置、缺少卡片或本次仍失败则返回 False，
        由调用方继续使用原来的坐标网格应急兜底。
        """
        目标英雄 = str(getattr(self, "刷熟练度英雄", "") or "").strip()
        备用英雄 = str(getattr(self, "备用英雄", "") or "").strip()
        if not 备用英雄:
            TimeECHO("未配置备用英雄，改用原坐标网格兜底")
            return False
        if 备用英雄 == 目标英雄:
            TimeECHO(f"备用英雄与目标英雄相同[{备用英雄}]，忽略备用英雄")
            return False
        备用卡片 = self.英雄卡片文件(备用英雄)
        if 备用卡片 is None:
            TimeECHO(
                f"备用英雄[{备用英雄}]缺少卡片模板(assets/hero_{备用英雄}.png)，"
                "改用原坐标网格兜底"
            )
            return False
        try:
            预算 = 5.0 if 剩余秒数 is None else float(剩余秒数)
        except (TypeError, ValueError):
            预算 = 5.0
        预算 = max(1.5, min(5.5, 预算))
        TimeECHO(
            f"目标英雄[{目标英雄 or '当前目标'}]未能选中，"
            f"改用备用英雄[{备用英雄}]，剩余预算{预算:.1f}s"
        )
        return bool(
            self.选择英雄_卡片匹配(
                英雄名=备用英雄,
                英雄卡片=备用卡片,
                最大滑动=max(2, min(6, int(最多重试) + 2)),
                允许备用英雄=False,
                回退坐标网格=False,
                切换默认排序=not 排序已切换,
                时间预算秒=预算,
                最大分路轮次=1,
            )
        )
    #

    def 切换英雄排序为默认(self, 面板区域=(548, 45, 850, 250)):
        """
        选英雄前把英雄列表排序切回"英雄名称"(默认排序)。
        原因: 战力/熟练度排序会在头像下方多一条数值条幅, 卡片外观变化会导致卡片匹配失败。
        做法: 点列表右上角排序控件(位置固定) -> 面板弹出后, 用**模板匹配**找"英雄名称"选项再点
              (练习房间的排序面板带搜索框、正式匹配的面板没有搜索框, 高度不一样,
               所以选项不能用写死坐标, 必须靠模板找)。
        找不到面板/选项就放弃(不影响后续: 卡片匹配带多尺度兜底)。
        """
        控件pos = (0.289, -0.259)      # 列表右上角排序控件(1920x1080 实测约 (1515, 42))
        图名称 = self.载入模板("tpl_sort_name.png", 960)
        图战力 = self.载入模板("tpl_sort_power.png", 960)
        if 图名称 is None:
            TimeECHO("缺少 tpl_sort_name.png, 跳过排序切换")
            return False
        实际屏幕 = self.截图横屏()
        屏幕 = self.转960画面(实际屏幕)
        if 屏幕 is None:
            return False
        缩放 = 实际屏幕.shape[1] / 960.0

        def 还原坐标(点):
            return (int(round(点[0] * 缩放)), int(round(点[1] * 缩放)))

        # a) 排序面板已经开着(能看到"英雄名称"选项) -> 直接点它
        分, 心 = self.匹配模板(屏幕, 图名称, 区域=面板区域)
        if 分 >= 0.80:
            touch(还原坐标(心))
            TimeECHO(f"排序面板已开着, 点击'英雄名称'切回默认排序(匹配{分:.2f})")
            sleep(1)
            return True
        # (注: 曾经想用"排序控件上的文字"快速判断是否已是默认排序, 实测该位置文字会变、
        #  容易误判导致跳过切换, 所以删掉了这个快捷判断, 一律走下面的面板匹配)
        self.Tool.touch_record_pos(控件pos, self.移动端.resolution, "英雄排序控件")
        sleep(1.5)
        实际屏幕 = self.截图横屏()
        屏幕 = self.转960画面(实际屏幕)
        if 屏幕 is None:
            return False
        缩放 = 实际屏幕.shape[1] / 960.0
        # c) 面板弹出后, 用模板找"英雄名称"选项(面板高低不同, 不能写死坐标)
        分名称, 心名称 = self.匹配模板(屏幕, 图名称, 区域=面板区域)
        分战力 = 0.0
        if 图战力 is not None:
            分战力, _ = self.匹配模板(屏幕, 图战力, 区域=面板区域)
        if 分名称 >= 0.80:
            touch(还原坐标(心名称))
            TimeECHO(f"排序面板已弹出, 点击'英雄名称'切回默认排序(匹配{分名称:.2f}, 战力样式匹配{分战力:.2f})")
            sleep(1)
            return True
        if 分战力 >= 0.80:
            TimeECHO(f"当前排序是'英雄战力'但没找到'英雄名称'选项(匹配{分名称:.2f}), 跳过")
        else:
            TimeECHO(f"排序面板未识别(名称样式{分名称:.2f}/战力样式{分战力:.2f}), 可能已是默认排序, 跳过")
        self.Tool.touch_record_pos(控件pos, self.移动端.resolution, "收起排序面板")
        sleep(1)
        return False
    #

    def 匹配当前屏英雄卡片(self, 小屏, 模板列表, 列表区域):
        """在 960x540 的小屏里匹配当前屏的英雄卡片，返回 (命中信息或None, 本屏最高分)。"""
        import cv2
        最佳 = None
        本屏最高分 = 0.0
        for 模板名, 模板图, 模板阈值 in 模板列表:
            for 比例 in (1.0, 0.9, 0.8):
                if 比例 >= 0.999:
                    试图 = 模板图
                else:
                    试图 = cv2.resize(
                        模板图,
                        (
                            max(8, int(模板图.shape[1] * 比例)),
                            max(8, int(模板图.shape[0] * 比例)),
                        ),
                    )
                试分, 试心 = self.匹配模板(小屏, 试图, 区域=列表区域)
                本屏最高分 = max(本屏最高分, 试分)
                if 试分 >= 模板阈值 and (最佳 is None or 试分 > 最佳["分数"]):
                    最佳 = {
                        "分数": 试分,
                        "中心": 试心,
                        "比例": 比例,
                        "模板名": 模板名,
                        "模板图": 试图,
                    }
        return 最佳, 本屏最高分
    #

    def 回到英雄列表顶部(
        self,
        最大滑动=4,
        列表区域=(0, 32, 845, 513),
        目标模板列表=None,
    ):
        """
        分路切换后准备重新选择：目标卡片仍在当前屏时直接返回，减少倒计时消耗；
        不在当前屏时重新展开列表并滑回顶部，返回滑完后的 960x540 画面。
        """
        import cv2
        实际 = self.截图横屏()
        小屏 = self.转960画面(实际)
        if 小屏 is None:
            return None
        if 目标模板列表 is not None:
            当前命中, _ = self.匹配当前屏英雄卡片(小屏, 目标模板列表, 列表区域)
            if 当前命中 is not None:
                return 小屏
        # 分路弹窗关闭后，部分版本会把英雄列表收回默认的窄列表；先重新展开，否则根本扫不到目标卡片。
        展开图 = self.载入模板("tpl1689666324375.png", 960)
        if 展开图 is not None:
            分, 心 = self.匹配模板(小屏, 展开图, 区域=列表区域)
            if 分 > 0.80:
                h, w = 实际.shape[:2]
                实际心 = (
                    int(round(心[0] * w / 960.0)),
                    int(round(心[1] * h / 540.0)),
                )
                touch(实际心)
                sleep(1.2)
                实际 = self.截图横屏()
                小屏 = self.转960画面(实际)
                if 小屏 is None:
                    return None
        for _ in range(max(1, int(最大滑动))):
            h, w = 实际.shape[:2]
            swipe(
                (int(0.36 * w), int(0.16 * h)),
                (int(0.36 * w), int(0.86 * h)),
                duration=0.32,
            )
            sleep(0.45)
            实际 = self.截图横屏()
            当前 = self.转960画面(实际)
            if 当前 is None:
                break
            x0, y0, x1, y1 = 列表区域
            变化像素 = int(
                (
                    cv2.absdiff(
                        小屏[y0:y1, x0:x1],
                        当前[y0:y1, x0:x1],
                    ).max(axis=2)
                    > 30
                ).sum()
            )
            小屏 = 当前
            if 变化像素 < 260:
                break
        return 小屏
    #

    def 选择英雄_卡片匹配(
        self,
        英雄名=None,
        英雄卡片=None,
        最大滑动=10,
        阈值=0.88,
        裁边=0.10,
        允许备用英雄=True,
        回退坐标网格=True,
        切换默认排序=True,
        时间预算秒=None,
        最大分路轮次=3,
    ):
        """
        选英雄: 用"英雄卡片模板"在英雄列表里匹配定位, 匹配到哪就点哪 —— 不依赖英雄排序、
                 不受账号差异和新英雄插队影响。当前屏幕没找到就滑动列表继续找。
        找不到时回退到坐标网格方案(选择英雄_坐标网格)。
        换英雄: 在 WZRY.0.运行模式.txt 里写一行 self.刷熟练度英雄 = "英雄名" 即可(见下)。
        备用英雄: 配置了 self.备用英雄 时，本方法选不上会先尝试备用英雄；未配置才走坐标兜底。
                也可以直接调用时传参: self.选择英雄_卡片匹配(英雄名="瑶")
        英雄卡片: 默认按名字去 assets/ 找 hero_<英雄名>.png (英雄卡片库, 完整卡片图);
                找不到就报错并回退坐标网格。
        裁边: 横向各裁掉这个比例(默认10%)。匹配时会准备两套模板:
              ① 整张卡片  ② 卡片上部(横向裁边、纵向取 10%~62%)
              因为"英雄名称"排序下整张卡片最准(0.94~0.98), 而"战力/熟练度"排序会在卡片
              下半部分多出名字/数值条幅, 整张只有 0.76, 改用上部就能到 0.98。
              每套再按 1.0/0.9/0.8 三种缩放各匹配一次, 取最高分(共6次, 约0.5秒)。
        注意: 选英雄只有20秒倒计时, 所以统一缩到 960x540 后做 cv2 匹配,
              比直接在 1080p 上匹配快约 4 倍；分路冲突后回到列表顶部重新找，保证二次选择可靠。
        """
        import time
        import cv2
        t0 = time.time()
        英雄名 = 英雄名 or getattr(self, "刷熟练度英雄", None) or "云缨"
        备用名 = str(getattr(self, "备用英雄", "") or "").strip()
        可使用备用 = bool(允许备用英雄 and 备用名 and 备用名 != 英雄名)
        if 时间预算秒 is None:
            # 配了备用英雄时先给主英雄 13 秒，剩下约 5 秒留给备用英雄。
            时间预算秒 = 13.0 if 可使用备用 else 17.5
        截止时间 = t0 + max(1.5, float(时间预算秒))

        def 失败兜底():
            if not 回退坐标网格:
                return False
            if 可使用备用:
                剩余 = max(1.5, min(5.0, (t0 + 18.0) - time.time()))
                if self.选择备用英雄(剩余秒数=剩余, 排序已切换=True):
                    return True
                return self.选择英雄_坐标网格(允许备用英雄=False)
            return self.选择英雄_坐标网格()

        英雄卡片 = 英雄卡片 or self.英雄卡片文件(英雄名)
        if 英雄卡片 is None:
            TimeECHO(f"没找到[{英雄名}]的卡片模板(assets/hero_{英雄名}.png)")
            return 失败兜底()
        实际屏幕 = self.截图横屏()
        小屏 = self.转960画面(实际屏幕)
        if 小屏 is None:
            TimeECHO("截图失败，尝试备用英雄或坐标兜底")
            return 失败兜底()
        卡片图 = self.载入模板(英雄卡片, 960)
        if 卡片图 is None:
            TimeECHO(f"卡片模板不存在或读取失败[{英雄卡片}]")
            return 失败兜底()
        # 准备两套模板(带各自的阈值):
        #   ① 整张卡片 —— 最可靠(名称排序下 0.94~0.99), 阈值 0.88
        #   ② 卡片上部 —— 用于"战力/熟练度排序没切成功"的兜底(实测 0.978),
        #      但它信息量少、容易误匹配(实测别的英雄能到0.92), 所以阈值提到 0.95
        模板列表 = []
        if 0 < 裁边 < 0.4:
            裁x = int(卡片图.shape[1] * 裁边)
            上, 下 = int(卡片图.shape[0] * 0.10), int(卡片图.shape[0] * 0.62)
            if 卡片图.shape[1] - 2 * 裁x > 10 and 下 - 上 > 10:
                模板列表.append(("上部", 卡片图[上:下, 裁x:卡片图.shape[1] - 裁x], 0.95))
        模板列表.append(("整张", 卡片图, 阈值))
        # 以下坐标全部是 960x540 基准；只找英雄网格，避免误匹配右侧英雄展示区。
        列表区域 = (0, int(0.06 * 540), int(0.88 * 960), int(0.95 * 540))

        def 还原坐标(点960):
            h, w = 实际屏幕.shape[:2]
            return (
                int(round(点960[0] * w / 960.0)),
                int(round(点960[1] * h / 540.0)),
            )

        # 1) 列表收起时, 先点列表右侧箭头展开(用项目自带模板便宜地判断)
        展开图 = self.载入模板("tpl1689666324375.png", 960)
        if 展开图 is not None:
            分数, 中心 = self.匹配模板(小屏, 展开图, 区域=列表区域)
            if 分数 > 0.80:
                TimeECHO(f"展开英雄列表(匹配{分数:.2f})")
                touch(还原坐标(中心))
                sleep(1.2)
        # 1.5) 每次选英雄前把排序切回默认(英雄名称): 战力/熟练度排序会在头像下多出数值条幅,
        #      卡片外观变化会让匹配失败(实测踩过), 所以先切回来再找卡片
        if 切换默认排序:
            try:
                self.切换英雄排序为默认()
            except Exception as e:
                TimeECHO(f"切换英雄排序异常(忽略, 后面有多尺度兜底): {e}")
        实际屏幕 = self.截图横屏()
        小屏 = self.转960画面(实际屏幕)
        if 小屏 is None:
            TimeECHO("切换排序后截图失败，尝试备用英雄或坐标兜底")
            return 失败兜底()
        # 2) 逐屏找卡片: 命中就点并校验是否真的选中; 没命中就把列表往上翻一屏再找
        #    若英雄的"推荐分路"被真人队友抢了, 卡片会变灰 —— 实测变灰的英雄仍然能选,
        #    只是点下去会弹"调整分路", 必须先换一条分路才能选上, 所以这里要重来几轮。
        滑动方向 = "后"   # 先在列表里往后翻; 翻不动了会自动改成往回翻
        _最大分路轮次 = max(1, int(最大分路轮次))
        _分路轮次 = 0
        已尝试分路 = set()
        _翻页 = 0
        while _翻页 <= 最大滑动 and time.time() < 截止时间:
            实际屏幕 = self.截图横屏()
            小屏 = self.转960画面(实际屏幕)
            if 小屏 is None:
                sleep(0.5)
                _翻页 += 1
                continue
            # 两套模板 × 三种缩放，命中后记录该屏画面，供点击前判断卡片是否变灰。
            最佳, 本屏最高分 = self.匹配当前屏英雄卡片(小屏, 模板列表, 列表区域)
            if 最佳 is not None:
                分数 = 最佳["分数"]
                中心 = 最佳["中心"]
                最佳比例 = 最佳["比例"]
                最佳模板 = 最佳["模板名"]
                最佳模板图 = 最佳["模板图"]
                # 卡片变灰 = 推荐分路被真人队友占了。这时点下去不是没反应, 而是弹"调整分路":
                # 换掉分路后仍然能选到目标英雄, 所以先点下去, 弹窗交给 处理分路冲突弹窗()
                if 最佳模板图 is not None and self.卡片变灰了吗(小屏, 中心, 最佳模板图):
                    TimeECHO(f"[{英雄名}]卡片变灰: 推荐分路被真人队友占了, 点它试试(会弹'调整分路')")
                实际中心 = 还原坐标(中心)
                touch(实际中心)
                TimeECHO(f"第{_翻页+1}屏匹配到[{英雄名}]卡片{实际中心}(匹配{分数:.2f}, {最佳模板}模板, 尺度{最佳比例:.2f}), 已点击, 累计{time.time()-t0:.1f}s")
                sleep(0.75)
                # 先看有没有弹"调整分路"(推荐分路被真人队友抢了)。弹窗开着时右下角"确定"是灰的,
                # 所以必须先处理弹窗、再判断英雄选中没。
                有弹窗 = self.处理分路冲突弹窗(已尝试分路=已尝试分路)
                if 有弹窗:
                    _分路轮次 += 1
                    TimeECHO(f"分路弹窗已处理(第{_分路轮次}轮)")
                    sleep(0.35)
                    if _分路轮次 <= _最大分路轮次:
                        TimeECHO(
                            f"分路已变更, 重新点击目标英雄[{英雄名}]"
                            f"(第{_分路轮次}/{_最大分路轮次}轮)"
                        )
                        self.回到英雄列表顶部(
                            列表区域=列表区域,
                            目标模板列表=模板列表,
                        )
                        滑动方向 = "后"
                        _翻页 = 0
                        continue
                    TimeECHO(f"分路冲突处理了{_分路轮次}轮还选不上[{英雄名}]")
                    return 失败兜底()
                # 只有本次确实点击了目标卡片、没有分路弹窗且金色“确定”出现，才算选中。
                if self.判断英雄已选中():
                    TimeECHO(f"已选中[{英雄名}], 选英雄共耗时{time.time()-t0:.1f}s")
                    return True
                TimeECHO(f"点击[{英雄名}]后未检测到已选中, 继续查找")
            else:
                TimeECHO(f"第{_翻页+1}屏未匹配到[{英雄名}]卡片(最高{本屏最高分:.2f}, 未达阈值)")
            if _翻页 >= 最大滑动:
                break
            # 英雄网格是竖向滚动的: 先往列表后面翻; 翻不动了就改为往回翻(目标英雄可能在前面)
            # (实测: 展开后的9列网格竖向滑动有效, 横向滑动完全无效; 收起的两列小列表不可滑)
            h, w = 实际屏幕.shape[:2]
            if 滑动方向 == "后":
                swipe((int(0.36 * w), int(0.88 * h)), (int(0.36 * w), int(0.14 * h)), duration=0.4)
            else:
                swipe((int(0.36 * w), int(0.14 * h)), (int(0.36 * w), int(0.88 * h)), duration=0.4)
            sleep(0.5)
            # 万一滑到底了(内容不动了), 就不再继续滑, 直接兜底
            当前 = self.转960画面(self.截图横屏())
            if 当前 is not None:
                x0, y0, x1, y1 = 列表区域
                变化像素 = int(
                    (
                        cv2.absdiff(
                            小屏[y0:y1, x0:x1],
                            当前[y0:y1, x0:x1],
                        ).max(axis=2)
                        > 30
                    ).sum()
                )
                _翻页 += 1
                if 变化像素 < 260:
                    if 滑动方向 == "后":
                        TimeECHO("已翻到列表末尾, 改为往回翻(目标英雄可能在前面)")
                        滑动方向 = "前"
                        _翻页 = max(0, _翻页 - 1)
                        continue
                    TimeECHO("列表两头都翻不动了, 停止滑动")
                    break
            else:
                _翻页 += 1
        # 3) 全部找不到 -> 回退坐标网格
        if not 回退坐标网格:
            TimeECHO(f"备用英雄[{英雄名}]未能在预算内选中")
            return False
        if not 可使用备用:
            TimeECHO(f"未匹配到[{英雄名}]卡片, 回退坐标网格选择英雄")
        return 失败兜底()
    #

    # ==================================================================================
    # 【已封存, 暂不启用】搜索框选英雄 (2026-09-12)
    #   实测结论: 正式匹配(5v5匹配/人机匹配)的选英雄界面 **没有搜索框**,
    #     "展开英雄列表 -> 列表右上角弹出搜索面板" 那套界面只在"人机练习房间"等
    #     自定义房间里才有。实机日志: NotFound 展开英雄列表 / touch 搜索面板展开 /
    #     NotFound 搜索框 -> 回退坐标网格选择英雄。
    #   因此这里把搜索版本保留下来备用(以后游戏若在匹配选英雄界面加回搜索框可直接启用),
    #     当前 进行人机匹配() 走的是坐标网格版本(见下面的调用处注释)。
    #   要启用: 把 进行人机匹配() 里的 选择英雄 段落换成调用本方法即可,
    #     依赖的模板: assets/tpl_search_box.png, tpl_search_btn.png, tpl_search_open.png
    # ==================================================================================
    def 选择英雄_搜索_未启用(self, 英雄名="云缨"):
        """
        [已封存, 暂不启用] 选英雄界面选择英雄(搜索框定位, 不受熟练度排序/账号影响)

        流程: 展开英雄列表 -> 弹出搜索面板 -> 点搜索框输入英雄名 -> 点搜索按钮
              -> 点搜索结果(列表第1列第1行, 即左上角)
        搜索框识别失败时, 回退到坐标网格方式(依赖 设置英雄字典() 计算出的坐标)
        """
        # 搜索面板模板(assets/ 中为960x540半尺寸录制图, 脚本在1920x1080下会自动放大2倍匹配)
        搜索框 = Template(r"tpl_search_box.png", record_pos=(0.2201, -0.1828), resolution=(960, 540))
        搜索按钮 = Template(r"tpl_search_btn.png", record_pos=(0.3135, -0.1828), resolution=(960, 540))
        搜索面板展开 = Template(r"tpl_search_open.png", record_pos=(0.2904, -0.2583), resolution=(960, 540))
        # 1) 英雄列表收起时, 点击列表右侧箭头展开(展开后此模板匹配不上, 不会误触)
        self.Tool.existsTHENtouch(self.图片.展开英雄列表, "展开英雄列表", savepos=False)
        sleep(3)
        # 2) 搜索面板未弹出时, 点列表右上角"英雄名称"控件弹出搜索面板
        if not exists(搜索按钮):
            self.Tool.existsTHENtouch(搜索面板展开, "搜索面板展开", savepos=False)
            sleep(2)
        # 3) 点击搜索输入框, 清空残留后输入英雄名(输入后列表立即过滤, 只剩匹配的英雄)
        if self.Tool.existsTHENtouch(搜索框, "搜索框", savepos=False):
            sleep(1)
            # 清空上局可能残留的搜索内容(输入框为空时删除无副作用)
            for _ in range(len(英雄名) + 6):
                G.DEVICE.adb.shell(["input", "keyevent", "67"])  # KEYCODE_DEL
                sleep(0.1)
            sleep(0.5)
            text(英雄名)  # Airtest的text(), Yosemite输入法支持中文
            sleep(2)
            # 4) 点击搜索按钮(输入即已过滤, 这里再点一次确保生效)
            self.Tool.existsTHENtouch(搜索按钮, "搜索按钮", savepos=False)
            sleep(2)
            # 5) 搜索结果固定在第1列第1行(左上角)
            self.Tool.touch_record_pos((-0.4579, -0.1819), self.移动端.resolution, "搜索结果英雄")
            sleep(1)
            return True
        # 搜索框识别失败时, 回退到原来的坐标网格选英雄
        TimeECHO("NotFound 搜索框, 回退坐标网格选择英雄")
        self.Tool.existsTHENtouch(self.参战英雄线路, "参战英雄线路", savepos=True)
        sleep(5)
        # 这里是用savepos的好处就是那个英雄的熟练度低点哪个英雄
        self.Tool.existsTHENtouch(self.参战英雄头像, "参战英雄头像", savepos=True)
        sleep(1)
        # 分路重复.png
        if exists(Template(r"tpl1689668119154.png", record_pos=(0.0, -0.156), resolution=(960, 540))):
            TimeECHO("分路冲突，切换英雄")
            # 分路重复取消按钮.png
            if self.Tool.existsTHENtouch(Template(r"tpl1689668138416.png", record_pos=(-0.095, 0.191), resolution=(960, 540)), "冲突取消英雄", savepos=False):
                # 选择备选英雄
                self.Tool.existsTHENtouch(self.备战英雄线路, "备战英雄线路", savepos=True)
                self.Tool.existsTHENtouch(self.备战英雄头像, "备战英雄头像", savepos=True)
        return False
    #

    def 进行人机匹配(self, times=0):
        # 调用此函数之前, 已经进入过房间了,此处不再进行校验
        #
        if not self.check_run_status():
            return True
        #
        if self.set_timelimit(istep=times, init=times == 0, timelimit=60*10, nstep=100, touch同步=True):
            return True
        #
        times = times+1
        #
        self.Tool.timelimit(timekey="确认匹配", limit=60*1, init=True)
        self.Tool.timelimit(timekey="超时确认匹配", limit=60*5, init=True)
        self.Tool.timelimit(timekey="未检测到确认匹配", limit=60*3, init=True)
        # 找到开始匹配按钮并点击；连续点击两次不会取消匹配，避免第一次点击失灵
        找到开始按钮, self.图片.房间中的开始按钮图标 = self.Tool.存在任一张图(self.图片.房间中的开始按钮图标, "房间中的开始匹配按钮", savepos=True)
        房间中的开始按钮 = self.图片.房间中的开始按钮图标[0]
        if not 找到开始按钮:
            TimeECHO(f"房间中，没找到开始匹配按钮, 可能图标有更新，建议查看仓库。尝试使用历史字典中的开始按钮")
        if not self.Tool.existsTHENtouch(房间中的开始按钮, "房间中的开始匹配按钮", savepos=True):
            TimeECHO(f"历史字典中不包含的开始匹配按钮，尝试计算字典坐标")
            self.Tool.touch_record_pos(房间中的开始按钮.record_pos, self.移动端.resolution, "房间中的开始匹配按钮")
        sleep(1)
        self.Tool.existsTHENtouch(房间中的开始按钮, "房间中的开始匹配按钮", savepos=True)
        sleep(1)
        自己确定匹配 = False
        队友确认匹配 = False
        自己曾经确定过匹配 = False
        while True:
            if self.Tool.存在同步文件():
                self.Tool.touch_record_pos(record_pos=self.图片.房间中的取消匹配图标.record_pos, resolution=self.移动端.resolution, keystr="房间中的取消匹配图标")
                return True
            if self.Tool.timelimit(timekey="超时确认匹配", limit=60*8, init=False):
                self.Tool.touch_record_pos(record_pos=self.图片.房间中的取消匹配图标.record_pos, resolution=self.移动端.resolution, keystr="房间中的取消匹配图标")
                return self.创建同步文件("超时太久,退出匹配")
            # 每隔3分钟，点击一次确定/取消匹配按钮
            if self.Tool.timelimit(timekey="未检测到确认匹配", limit=60*3, init=False):
                TimeECHO("没有找到确定匹配/3min")
                TimeECHO("再次点击确定匹配/3min")
                self.Tool.touch_record_pos(房间中的开始按钮.record_pos, self.移动端.resolution, "房间中的开始匹配按钮")
            #
            自己确定匹配 = self.Tool.existsTHENtouch(self.图片.确定匹配按钮, "确定匹配按钮")
            if not 自己确定匹配:
                # 偶尔可能突然掉后台了, 这里执行前台, 避免没有确定扣信誉分
                if not self.APPOB.前台APP(2):
                    content = "无法打开游戏, 可能闪退"
                    self.创建同步文件(content)
                    continue
            自己曾经确定过匹配 = 自己曾经确定过匹配 or 自己确定匹配
            if 自己曾经确定过匹配:
                # 检测是否进入选英雄界面
                队友确认匹配 = self.Tool.existsTHENtouch(self.图片.展开英雄列表, "英雄界面检测", savepos=False)
                #
            if 队友确认匹配:
                # 等一下，有的虚拟机他太卡了
                sleep(2)
                break
            else:
                # 新活动导致确定按钮改变时,强制点击
                TimeECHO("等待队友确认匹配中.... 强行点击确定坐标")
                self.Tool.touch_record_pos(self.图片.确定匹配按钮.record_pos, self.移动端.resolution, "确定匹配按钮")
                自己曾经确定过匹配 = True
        # 选择英雄
        if self.选择英雄:
            if self.自动选择英雄:  # and max(self.移动端.resolution) == 960:
                self.设置英雄字典()
            # 自定义英雄选择: 卡片模板匹配(抗排序/账号/新英雄插队), 失败自动回退坐标网格
            # 换英雄: 在 WZRY.0.运行模式.txt 写一行 self.刷熟练度英雄 = "英雄名" 即可
            if self.选择英雄_卡片匹配():
                # 确定英雄后一般要等待队友确定，这需要时间
                self.Tool.LoopTouch(Template(r"tpl1689666339749.png", record_pos=(0.421, 0.237), resolution=(960, 540)), "确定英雄", loop=6, savepos=False)
            else:
                TimeECHO("未确认目标英雄或备用英雄已选中，不再空等金色确定按钮")
        else:
            # 不选择英雄则多等待一会
            TimeECHO("不选择英雄, 则sleep一会")
            sleep(10)
        # 加载游戏界面
        self.Tool.timelimit(timekey="加载游戏", limit=60*5, init=True)
        点击加油按钮 = False  # 改为只加一次节省时间
        while True:
            self.无脑移动保护信誉分()
            加载中 = exists(self.图片.加载游戏界面)
            if 加载中:
                # 5s 输出一次, 避免太频繁
                if self.Tool.timelimit(timekey="加载游戏界面", limit=5, init=False, reset=False):
                    TimeECHO("加载游戏中.....")
                if not 点击加油按钮:
                    if not self.Tool.existsTHENtouch(self.图片.加载加油按钮, "加油按钮", savepos=False):
                        self.Tool.touch_record_pos(self.图片.加载加油按钮.record_pos, self.移动端.resolution, "加油按钮")
                    点击加油按钮 = True
            else:
                break
            if self.Tool.timelimit(timekey="加载游戏", limit=60*10, init=False):
                content = "加载游戏时间过长.....创建同步文件"
                return self.创建同步文件(content)
        #
        关闭技能介绍1 = Template(r"tpl1692951432616.png", record_pos=(0.346, -0.207), resolution=(960, 540))
        关闭技能介绍2 = Template(r"tpl1700918628072.png", record_pos=(-0.059, 0.211), resolution=(960, 540))
        self.无脑移动保护信誉分()
        self.Tool.existsTHENtouch(关闭技能介绍1, "关闭技能介绍1", savepos=False)
        self.无脑移动保护信誉分()
        self.Tool.existsTHENtouch(关闭技能介绍2, "关闭技能介绍2", savepos=False)
        #

    def 尝试从结算返回(self):
        """结算页优先点击正常的“返回房间/返回大厅”，成功返回 True。"""
        if self.对战结束返回房间:
            if self.静默点击模板(
                self.图片.返回房间按钮,
                "返回房间",
                阈值=0.86,
            ):
                sleep(7)
                self.网络优化()
                if self.判断房间中(处理=False):
                    return True
        else:
            返回大厅 = Template(
                r"tpl1689667243845.png",
                record_pos=(-0.082, 0.221),
                resolution=(960, 540),
                threshold=0.9,
            )
            if self.静默点击模板(返回大厅, "返回大厅", 阈值=0.86):
                sleep(7)
                确认返回大厅 = Template(
                    r"tpl1689667256973.png",
                    record_pos=(0.094, 0.115),
                    resolution=(960, 540),
                )
                self.静默点击模板(确认返回大厅, "确定返回大厅", 阈值=0.80)
                sleep(5)
                if self.判断大厅中(acce=False, 检测更新=True):
                    return True
        return False
    #

    def 结束人机匹配(self):
        TimeECHO(f"开始结束人机匹配:{self.对战模式}")
        if not self.check_run_status():
            return True
        self.Tool.timelimit(timekey="结束人机匹配", limit=60*15, init=True)
        #
        for i in range(5):
            self.无脑移动保护信誉分()
        initloop = True
        上次过渡提示 = 0.0
        while True:
            if not self.check_run_status():
                return True
            addtime = 60*10 if self.本循环参数.标准模式 else 0
            if self.Tool.timelimit(timekey="结束人机匹配", limit=60*25 + addtime, init=False):
                content = "结束人机匹配时间超时"
                return self.创建同步文件(content)
            #
            # 2026-09-13 实测: 胜利/失败横幅上的"点击屏幕继续"文字下移了(y≈1015), 模板已同步更新
            点击此处继续 = Template(r"tpl1727232003870.png", record_pos=(0.0, 0.2474), resolution=(960, 540))
            战令继续 = Template(r"tpl1756862825677.png", record_pos=(-0.128, 0.189), resolution=(960, 540))
            if self.Tool.timelimit(timekey="结束人机匹配", limit=60*10, init=False, reset=False):
                self.Tool.touch_record_pos(点击此处继续.record_pos, resolution=self.移动端.resolution, keystr=f"{fun_name(1)}.十分钟一次的点击此处继续")
                self.Tool.touch_record_pos(战令继续.record_pos, resolution=self.移动端.resolution, keystr=f"{fun_name(1)}.十分钟一次的点击战令继续")
                TimeECHO(f"⚠️ 警告: 若脚本长期卡在点击此处继续, 请检查是否应该更新资源")
            # 对战阶段，处理对战
            if self.判断对战中(处理=self.触摸对战):
                initloop = False
                # 正常的挂机模式, 检测到对战则sleep 30s
                if not self.触摸对战:
                    sleep(30)
                    continue
            # 水晶爆炸,随便点击画面跳过
            存在, self.图片.对战水晶爆炸页面元素 = self.Tool.存在任一张图(self.图片.对战水晶爆炸页面元素, "对战.对战水晶爆炸页面元素")
            if 存在:
                self.Tool.touch_record_pos(点击此处继续.record_pos, resolution=self.移动端.resolution, keystr=f"跳过水晶爆炸页面")
                sleep(10)
            if 存在 or (not initloop and self.触摸对战):  # 可能移动(加速对战)的时候误触了
                initloop = False
                # 团队结算画面
                self.Tool.touch_record_pos(点击此处继续.record_pos, resolution=self.移动端.resolution, keystr=f"点击此处继续+1")
                sleep(10)
                # 个人结算动画
                self.Tool.touch_record_pos(点击此处继续.record_pos, resolution=self.移动端.resolution, keystr=f"点击此处继续+2")
                sleep(10)
            #
            # 正常路径：结算动画结束后首先点“返回房间”，不经过旧版活动检测。
            if self.尝试从结算返回():
                return
            #
            # 兼容偶发的旧活动/新号提示：只有模板确实命中才点击，未命中的模板静默跳过，
            # 不再在每局结束时刷一串“NotFound 旧活动名称”的日志。
            if self.静默点击模板(点击此处继续, "结算界面继续", 阈值=0.80):
                sleep(3)
            每日任务进展 = Template(r"tpl1703772723321.png", record_pos=(0.004, -0.174), resolution=(960, 540))
            if self.静默点击模板(每日任务进展, "新号每日任务进展", 阈值=0.80):
                sleep(1)
            确定按钮 = Template(r"tpl1689667950453.png", record_pos=(-0.001, 0.111), resolution=(960, 540))
            for _ in range(3):
                if not self.静默点击模板(确定按钮, "活动奖励确定", 阈值=0.80):
                    break
                sleep(1)
            金色确定 = Template(r"tpl1694360310806.png", record_pos=(-0.001, 0.117), resolution=(960, 540))
            self.静默点击模板(金色确定, "结算金色确定", 阈值=0.80)
            if self.尝试从结算返回():
                return
            #
            # 避免选择英雄等原因导致进入对战页面延迟的问题
            if initloop:
                self.无脑移动保护信誉分()
                if self.判断对战中(处理=self.触摸对战):
                    initloop = False
                    continue
            #
            if not self.check_run_status():
                return
            #
            # 避免选择英雄等原因导致进入对战页面延迟的问题
            if initloop:
                self.无脑移动保护信誉分()
                if self.判断对战中(处理=self.触摸对战):
                    initloop = False
                    continue
            #
            # S37 更新了MVP结算动画
            # 前面检测到水晶爆炸时已经点过一轮<点击此处继续了>
            # 下面的是旧的点击此处继续的处理流程, 应该不会执行的, 为了减少运行时间, 将这部分代码后移到此处
            存在, _ = self.Tool.存在任一张图(self.图片.MVP结算画面, "团队.MVP结算画面")
            if 存在:
                sleep(5)
                if not self.Tool.existsTHENtouch(点击此处继续, f"{fun_name(1)}.点击此处继续"):
                    TimeECHO(f"无法找到.点击此处继续.可能叠加了英雄图层的原因")
                    self.Tool.touch_record_pos(点击此处继续.record_pos, resolution=self.移动端.resolution, keystr=f"{fun_name(1)}.点击此处继续")
                    sleep(10)
                #
                # S38更新, 还要多开一遍个人的MVP结算画面
                存在, _ = self.Tool.存在任一张图(self.图片.MVP结算画面[1:], "个人.MVP结算画面")
                if 存在:
                    if not self.Tool.existsTHENtouch(点击此处继续, f"{fun_name(1)}.点击此处继续"):
                        TimeECHO(f"无法找到.点击此处继续.可能叠加了英雄图层的原因")
                        self.Tool.touch_record_pos(点击此处继续.record_pos, resolution=self.移动端.resolution, keystr=f"{fun_name(1)}.MVP结算画面.点击此处继续")
                        sleep(10)
            #
            # 避免选择英雄等原因导致进入对战页面延迟的问题
            if initloop:
                self.无脑移动保护信誉分()
                if self.判断对战中(处理=self.触摸对战):
                    initloop = False
                    continue
            initloop = False
            #
            # 万一点到某处, 这是返回按钮
            if self.Tool.existsTHENtouch(Template(r"tpl1689667050980.png", record_pos=(-0.443, -0.251), resolution=(960, 540))):
                sleep(2)
                self.点击确定按钮()
                sleep(5)
            #
            # 调用结束人机匹配时, 通常是刚结束对战, 无需判断房间中还是大厅中的,
            # 因此把这几行判断放在最后
            # 已返回房间或大厅
            if self.判断房间中(处理=False):
                return
            #
            if self.判断大厅中(acce=True):
                return
            # 健康系统直接重新同步
            if self.健康系统_常用命令():
                return True
            # 真正的前台/进程异常才按闪退处理；正常结算动画过渡只等待重试。
            if not self.APPOB.前台APP(1):
                content = "结束人机匹配过程中遇到游戏闪退"
                self.创建同步文件(content)
                return
            if self.静默点击模板(
                self.图片.登录界面开始游戏图标,
                "登录界面开始游戏",
                阈值=0.86,
            ):
                sleep(5)
                continue
            now = time.time()
            if now - 上次过渡提示 >= 20:
                TimeECHO("结算画面仍在切换，等待后继续识别")
                上次过渡提示 = now
            sleep(2)

# 状态判断
    #
    def quick判断界面(self, dt=60*60):
        """
        # 适合图片元素很多的情况，比如战绩页面、对战页面、房间页面
        #
        if self.quick判断界面() in [ "登录界面", "大厅中", "房间中", "对战中", "战绩页面"]:
            return False
        #
        """
        # 取出最容易的元素进行初筛
        # 这里的0都是被筛选过的元素
        大厅元素 = self.图片.大厅元素[0]
        房间元素 = self.图片.房间元素[0]
        对战元素 = self.图片.对战图片元素[0]
        对战tag = "对战中"
        战绩元素 = self.图片.战绩页面元素[0]
        元素集合 = [大厅元素, 房间元素, 对战元素, 战绩元素]
        if self.当前界面 == "房间中":
            元素集合 = [房间元素, 对战元素, 大厅元素, 战绩元素]
        if self.当前界面 == 对战tag:
            元素集合 = [对战元素, 战绩元素, 大厅元素, 房间元素]
        if self.当前界面 == "战绩页面":
            元素集合 = [战绩元素, 房间元素, 大厅元素, 对战元素]
        #
        # 极短时间内不重复判断
        # 此处不能调用 self.Tool.timelimit(timekey="当前界面", limit=10, init=False)
        # 因为调用后，会立刻重置 self.Tool.timedict["当前界面"] ，而又没有修改 self.当前界面 的内容，会卡死循环
        # 因此采用复制时间戳的方式
        try:  # 直接读取字典容易错，采用try的方式
            self.Tool.timedict["quick判断界面"] = max(self.Tool.timedict["quick判断界面"], self.Tool.timedict["当前界面"])
        except:
            self.Tool.timedict["quick判断界面"] = 0
        #
        if not self.Tool.timelimit(timekey="quick判断界面", limit=10, init=False):
            return self.当前界面
        #
        存在, 元素集合 = self.Tool.存在任一张图(元素集合, f"{fun_name(2)}.quick判断界面")
        if not 存在:
            return "未知"
        #
        self.Tool.timelimit(timekey="quick判断界面", limit=10, init=True)
        # 存在的情况下，可以快速出结果
        if 元素集合[0] == 大厅元素:
            self.当前界面 = "大厅中"
        elif 元素集合[0] == 房间元素:
            self.当前界面 = "房间中"
        elif 元素集合[0] == 对战元素:
            self.当前界面 = 对战tag
        elif 元素集合[0] == 战绩元素:
            self.当前界面 = "战绩页面"
        TimeECHO(f"{fun_name(2)}.quick判断界面:{self.当前界面}")
        return self.当前界面
        #
    #

    def 判断大厅中(self, acce=False, 检测更新=False, 强制判断更新=False):
        # 在安全的页面进行acce
        # 有些快速情况不适合加速，比如正在实时校验的登录游戏和进入大厅函数中.
        # 应该合理规划是否要 调用 self.判断大厅中()
        # 而不是无脑用acce减少判断时间
        # 在活动更新时, 无法判断大厅, 此时通过点击判断实现, 配合存储记忆
        #
        if "大厅判断.正确识别时间" not in self.Tool.var_dict.keys():
            self.Tool.var_dict["大厅判断.正确识别时间"] = 0
        if "大厅判断.活动更新时间" not in self.Tool.var_dict.keys():
            self.Tool.var_dict["大厅判断.活动更新时间"] = 0
        #
        if acce:
            #
            if self.quick判断界面() in ["登录界面", "房间中", "对战中", "战绩页面"]:
                return False
            if self.当前界面 == "大厅中":
                if self.Tool.timelimit(timekey="当前界面", limit=60, init=False):
                    self.当前界面 = "未知"
                else:
                    TimeECHO(f"{fun_name(1)}.采用历史的判断结果判定当前处在:{self.当前界面}")
                    return True
            elif self.当前界面 == "房间中":
                if not self.Tool.timelimit(timekey="当前界面", limit=30, init=False):
                    TimeECHO(f"{fun_name(1)}.采用历史的判断结果判定当前处在:{self.当前界面}")
                    return False
            elif self.当前界面 == "登录界面":
                if not self.Tool.timelimit(timekey="当前界面", limit=20, init=False):
                    TimeECHO(f"{fun_name(1)}.采用历史的判断结果判定当前处在:{self.当前界面}")
                    return False
        #
        if not self.APPOB.前台APP(0):
            self.当前界面 = "未知"
            return False
        存在, self.图片.大厅元素 = self.Tool.存在任一张图(self.图片.大厅元素, "大厅元素")
        #
        if 存在:
            self.Tool.var_dict["大厅判断.正确识别时间"] = time.time()
            self.Tool.var_dict["大厅判断.活动更新时间"] = 0
        else:
            now = time.time()
            delta_time = 60*60*24*2
            if 检测更新:
                if now - self.Tool.var_dict["大厅判断.正确识别时间"] > delta_time:
                    强制判断更新 = True
                if now - self.Tool.var_dict["大厅判断.活动更新时间"] < delta_time:
                    强制判断更新 = True
            # 在游戏更新时, 大厅图标识别失败, 通过强制点击对战, 根据是否有5v5进行判断
            if 强制判断更新:
                TimeECHO(f"{fun_name(1)}.{fun_name(2)}活动更新,大厅界面改变,将采用动态判断措施")
                if self.Tool.existsTHENtouch(self.图片.大厅对战图标, "大厅对战", savepos=True):
                    if exists(self.图片.进入5v5匹配):
                        # 返回按钮
                        返回 = Template(r"tpl1694442171115.png", record_pos=(-0.441, -0.252), resolution=(960, 540))
                        self.Tool.LoopTouch(返回, "返回")
                        #
                        self.Tool.var_dict["大厅判断.正确识别时间"] = 0
                        self.Tool.var_dict["大厅判断.活动更新时间"] = time.time()
                        存在 = True
        self.Tool.save_dict(self.Tool.var_dict, self.dictfile)
        #
        if 存在:
            self.当前界面 = "大厅中"
            self.Tool.timelimit(timekey="当前界面", init=True)
            self.Tool.timelimit(timekey="账号在线", init=True)
        else:
            self.当前界面 = "未知"
            # 找不到对战画面时, 先排除"游戏闪退了" —— 闪退时同样没有对战元素,
            # 直接判定"对局结束"会让脚本去点结算按钮(实测踩过这个坑: 闪退后脚本乱点)
            if self.游戏闪退了吗():
                self.游戏崩溃恢复()
                return True     # 按"还在对局流程中"处理, 让调用方稍后重新判断界面
        #
        return 存在

    def 判断房间中(self, 处理=False, acce=False):
        if self.当前状态 in ["重新启动"]:
            TimeECHO(f"{fun_name(1)}: 当前状态 =  {self.当前状态}, return False")
            return
        #
        if acce:
            if self.quick判断界面() in ["大厅中", "对战中", "战绩页面"]:
                return False
            #
            if self.当前界面 == "房间中":
                if self.Tool.timelimit(timekey="当前界面", limit=60, init=False):
                    self.当前界面 = "未知"
                else:
                    TimeECHO(f"{fun_name(1)}.采用历史的判断结果判定当前处在:{self.当前界面}")
                    return True
            elif self.当前界面 == "对战中":
                if not self.Tool.timelimit(timekey="当前界面", limit=30, init=False):
                    TimeECHO(f"{fun_name(1)}.采用历史的判断结果判定当前处在:{self.当前界面}")
                    return False
            elif self.当前界面 == "登录界面":
                if not self.Tool.timelimit(timekey="当前界面", limit=60, init=False):
                    TimeECHO(f"{fun_name(1)}.采用历史的判断结果判定当前处在:{self.当前界面}")
                    return False
        #
        # 这些活动翻页元素一般只显示一次，回归账户/新用户每次进入房间都会提示
        if 处理:
            存在翻页活动, self.图片.房间翻页活动元素 = self.Tool.存在任一张图(self.图片.房间翻页活动元素, "房间翻页活动元素")
            if 存在翻页活动:
                # 存在之后，这个活动只出现一次,可以删除这个变量了
                del self.图片.房间翻页活动元素[0]
                活动翻页 = Template(r"tpl1707787154169.png", record_pos=(0.393, -0.01), resolution=(960, 540))
                self.Tool.LoopTouch(活动翻页, "房间中活动翻页", savepos=False)
                self.Tool.existsTHENtouch(self.图片.房间我知道了, "我知道了:翻页活动", savepos=False)
        #
        存在, self.图片.房间元素 = self.Tool.存在任一张图(self.图片.房间元素, "房间元素")
        #
        if 存在:
            self.当前界面 = "房间中"
            self.Tool.timelimit(timekey="当前界面", init=True)
            self.Tool.timelimit(timekey="账号在线", init=True)
            # 减少判断次数,不用担心图片太少的问题,每日会重新更新图片
            del self.图片.房间元素[1:]
            if len(self.图片.房间翻页活动元素) > 0:
                if not exists(self.图片.房间翻页活动元素[-1]):
                    del self.图片.房间翻页活动元素[-1]
            #
            # 删除翻页元素, 加速流程, 极少的概率会出现多次翻页的活动,(如果出现了就让脚本无法进房最后卡住同步重新导入翻页活动即可)
            if 处理 and len(self.图片.房间翻页活动元素) > 1:
                del self.图片.房间翻页活动元素[1:]
        else:
            self.当前界面 = "未知"
        #
        return 存在

    def 游戏进程在吗(self):
        """
        用 adb 查游戏进程是否还活着(闪退后进程会消失)。
        查不到就当"还在", 避免因 adb 异常误判。
        """
        try:
            out = G.DEVICE.adb.shell(["pidof", self.APPID])
            return bool(out and str(out).strip())
        except Exception as e:
            TimeECHO(f"查询游戏进程失败(按'还在'处理): {e}")
            return True
    #

    def 游戏闪退了吗(self):
        """
        判断游戏是否闪退/掉后台:
          1) 进程没了  -> 一定闪退了
          2) 进程在, 但前台不是游戏 -> 可能被切到后台(也算需要处理)
        """
        if not self.游戏进程在吗():
            TimeECHO("★检测到游戏进程不存在(闪退)")
            return True
        try:
            if not self.APPOB.前台APP(0):
                TimeECHO("★游戏不在前台(可能被切后台/正在重启)")
                return True
        except Exception as e:
            TimeECHO(f"前台判断异常(忽略): {e}")
        return False
    #

    def 游戏崩溃恢复(self):
        """
        游戏闪退后的恢复: 重启APP -> 重新登录 -> 让调用方重新判断界面。
        做了两层保护: 120秒冷却 + 每局最多3次, 避免"闪退-重启"死循环。
        返回 True 表示已经尝试过恢复(调用方应稍后重新判断界面)。
        """
        key = "游戏崩溃恢复"
        if not self.Tool.timelimit(timekey=key, limit=120, init=False):
            TimeECHO("刚刚恢复过(120秒冷却中), 先不重复重启")
            return False
        self.Tool.timelimit(timekey=key, limit=120, init=True)
        次数 = int(self.Tool.var_dict.get("运行参数.本局闪退次数", 0)) + 1
        self.Tool.var_dict["运行参数.本局闪退次数"] = 次数
        TimeECHO(f"★游戏闪退恢复: 本局第{次数}次")
        if 次数 > 3:
            self.创建同步文件(f"本局游戏闪退{次数}次, 停止以免死循环")
            return False
        try:
            self.APPOB.关闭APP()
        except Exception as e:
            TimeECHO(f"关闭APP异常(忽略): {e}")
        sleep(5)
        try:
            self.APPOB.打开APP()
        except Exception as e:
            TimeECHO(f"打开APP异常: {e}")
        sleep(20)
        try:
            if self.快速登录到大厅():
                self.当前界面 = "大厅中"
                TimeECHO("闪退后快速重进大厅完成")
            else:
                TimeECHO("快速重进大厅未完成，进入旧版兼容登录流程")
                self.登录游戏()          # 处理"开始游戏"按钮/公告/年龄提示等
        except Exception as e:
            TimeECHO(f"重启后登录异常: {e}")
        self.当前界面 = "未知"
        self.当前状态 = "状态检查"
        sleep(5)
        return True
    #

    def 判断对战中(self, 处理=False, acce=False):
        if self.当前状态 in ["重新启动"]:
            TimeECHO(f"{fun_name(1)}: 当前状态 =  {self.当前状态}, return False")
            return False
        #
        if acce:
            if self.quick判断界面() in ["大厅中", "房间中", "战绩页面"]:
                return False
            #
            if self.当前界面 == "对战中":
                if self.Tool.timelimit(timekey="当前界面", limit=60, init=False):
                    self.当前界面 = "未知"
                else:
                    TimeECHO(f"{fun_name(1)}.采用历史的判断结果判定当前处在:{self.当前界面}")
                    对战中 = True
            elif self.当前界面 == "大厅中":
                if not self.Tool.timelimit(timekey="当前界面", limit=30, init=False):
                    TimeECHO(f"{fun_name(1)}.采用历史的判断结果判定当前处在:{self.当前界面}")
                    return False
            elif self.当前界面 == "登录界面":
                if not self.Tool.timelimit(timekey="当前界面", limit=60, init=False):
                    TimeECHO(f"{fun_name(1)}.采用历史的判断结果判定当前处在:{self.当前界面}")
                    return False
        #
        对战中, self.图片.对战图片元素 = self.Tool.存在任一张图(self.图片.对战图片元素, "对战图片元素")
        if 对战中:
            self.当前界面 = "对战中"
            self.Tool.timelimit(timekey="当前界面", init=True)
            self.Tool.timelimit(timekey="账号在线", init=True)
        else:
            self.当前界面 = "未知"
        #
        if 对战中:
            TimeECHO(f"{fun_name(1)}:正在对战")
        if not 对战中:
            TimeECHO(f"{fun_name(1)}:没有对战")
        if not 处理 or not 对战中:
            return 对战中
        #
        # 开始处理加速对战
        TimeECHO("加速对战中:建议把自动买装备和自动技能加点打开,更真实一些")
        self.Tool.timelimit(timekey="endgame", limit=60*30, init=True)
        self.Tool.timelimit(timekey="check_run_status", limit=60, init=True)
        # 识别到的位置
        移动pos = False
        普攻pos = False
        移动poskey = f"移动pos({self.mynode})"
        普攻poskey = f"普攻pos({self.mynode})"
        # 开始模拟人手点击
        # 通过变量initloop, 尽可能的减少空闲时间, 移动英雄
        # 第一个循环一定是对战状态, 不用再次识别了
        initloop = True
        while initloop or self.判断对战中(处理=False):
            TimeECHO("加速对战中:对战按钮")
            if self.Tool.timelimit(timekey="check_run_status", limit=60, init=False):
                if not self.check_run_status():
                    return False
            if self.Tool.存在同步文件():
                return True
            if not initloop:
                # 移动按钮
                if not 移动pos:
                    # 每一次尝试采用新的位置，存在则更新，不存在则使用旧的
                    _, self.图片.移动S = self.Tool.存在任一张图(self.图片.移动S, 移动poskey, savepos=True)
                    if 移动poskey in self.Tool.var_dict.keys():
                        移动pos = self.Tool.var_dict[移动poskey]
                        touch(移动pos)
            else:
                if 普攻poskey in self.Tool.var_dict.keys():
                    touch(self.Tool.var_dict[普攻poskey])
                initloop = False
            #
            # 普攻按钮是实心的, 一定可以识别成功
            if not 普攻pos:
                # 每一次尝试采用新的位置，存在则更新，不存在则使用旧的
                _, self.图片.普攻S = self.Tool.存在任一张图(self.图片.普攻S, 普攻poskey, savepos=True)
                if 普攻poskey in self.Tool.var_dict.keys():
                    普攻pos = self.Tool.var_dict[普攻poskey]
            #
            if 移动pos:
                if os.path.exists(self.触摸对战FILE):
                    content = self.Tool.readfile(self.触摸对战FILE)
                else:
                    content = [""]
                # 如果有血条在第一行，则进行下面的测试代码
                # 很难判断成功
                if len(content) > 1:
                    if "血条" in content[0]:
                        del content[0]
                        # 针对血条调整运动方向
                        vector = None
                        存在敌方, self.图片.敌方血条 = self.Tool.存在任一张图(self.图片.敌方血条, "敌方血条元素")
                        if 存在敌方:
                            vector = [-0.2, random.random()/5]
                        else:
                            存在友方, self.图片.友方血条 = self.Tool.存在任一张图(self.图片.友方血条, "友方血条元素")
                            if 存在友方:
                                vector = [0.2, random.random()/5]
                        if vector:
                            TimeECHO("针对英雄调整位置")
                            for i in range(10):
                                swipe(移动pos, vector=[x, y])
                #
                # 随机移动和攻击
                TimeECHO("加速对战中:移动按钮")
                x = None
                inputxy = content
                if len(inputxy) > 1:
                    try:
                        x = float(inputxy[0])
                        y = float(inputxy[1])
                        TimeECHO("\t x=%5.3f, \t y=%5.3f" % (x, y))
                    except:
                        TimeErr(f" not found x y in [{self.触摸对战FILE}]")
                for i in range(random.randint(1, 5)):
                    if not x:
                        # 默认(右,下)方向
                        x = 0.2+random.random()/5
                        y = -0.2+random.random()/5
                    swipe(移动pos, vector=[x, y])
                    #
                    if 普攻pos:
                        sleep(0.2)
                        touch(普攻pos)
            #
            if 普攻pos:
                touch(普攻pos)
            #
            # 这种不重要的功能, 不进行识别, 仅适配960x540, 其他分辨率没有该功能
            # 如果所有都点击一次, 容易在对战结束时,点到奇怪的地方, 所以这里只点一下
            if max(self.移动端.resolution) == 960:
                # 3技能英雄点击技能
                所有技能图标 = [self.图片.对战31技能, self.图片.对战32技能, self.图片.对战33技能]
                技能图标 = 所有技能图标[random.randint(0, len(所有技能图标)-1)]
                self.Tool.touch_record_pos(record_pos=技能图标.record_pos, resolution=self.移动端.resolution, keystr="对战技能图标")
                点击按钮 = random.randint(0, 8)
                if 点击按钮 == 0:
                    self.Tool.touch_record_pos(record_pos=self.图片.对战点赞按钮.record_pos, resolution=self.移动端.resolution, keystr="对战点赞按钮")
                elif 点击按钮 == 1:
                    self.Tool.touch_record_pos(record_pos=self.图片.对战主动技能.record_pos, resolution=self.移动端.resolution, keystr="对战主动技能")
                elif 点击按钮 == 2:
                    self.Tool.touch_record_pos(record_pos=self.图片.对战主动装备.record_pos, resolution=self.移动端.resolution, keystr="对战主动装备")
                elif 点击按钮 == 3:
                    self.Tool.touch_record_pos(record_pos=self.图片.对战买装备左.record_pos, resolution=self.移动端.resolution, keystr="对战买装备左")
                elif 点击按钮 == 4:
                    self.Tool.touch_record_pos(record_pos=self.图片.对战买装备右.record_pos, resolution=self.移动端.resolution, keystr="对战买装备右")
                elif 点击按钮 == 5:
                    self.Tool.touch_record_pos(record_pos=self.图片.对战恢复按钮.record_pos, resolution=self.移动端.resolution, keystr="对战恢复按钮")
                elif 点击按钮 >= 6:
                    技能图标 = 所有技能图标[点击按钮 % 3]
                    self.Tool.touch_record_pos(record_pos=技能图标.record_pos, resolution=self.移动端.resolution, keystr="对战技能图标", savepos=True)
                    # 有些技能需要滑动释放
                    技能pos = self.Tool.var_dict["对战技能图标"]
                    swipe(技能pos, vector=[0.2,-0.2])
            #
            if self.Tool.timelimit(timekey="endgame", limit=60*30, init=False):
                content = "对战中游戏时间过长,大概率卡死了"
                self.创建同步文件(content)
                return False
        return True

    def 无脑移动保护信誉分(self):
        # 5v5 人机模式原本就不执行额外移动；保留空方法供现有流程调用。
        return

    def 健康系统(self):
        if exists(Template(r"tpl1689666921933.png", record_pos=(0.122, -0.104), resolution=(960, 540))):
            TimeECHO("您已禁赛")
            确定 = Template(r"tpl1693660628972.png", record_pos=(-0.003, 0.118), resolution=(960, 540))
            self.Tool.existsTHENtouch(确定, "确定禁赛")
            return True
        return False

    def 健康系统_常用命令(self):
        if self.健康系统():
            self._健康系统触发停止 = True
            TimeECHO("检测到健康系统强制休息提示：停止脚本，不会自动重新匹配")
            TimeECHO("请休息结束后手动重新启动脚本")
            return True
        else:
            return False

    def 设置英雄字典(self):
        # ---- 自定义英雄选择 (刷熟练度) ----
        # 换英雄只改下面两行
        #   英雄分路: "全部" / "对抗" / "打野" / "中路" / "发育" / "游走"
        #   英雄位置: (列, 行)  列1~9, 行1~4
        # 前提: 游戏选英雄界面排序设为"熟练度"(已设置, 游戏会记住)
        英雄分路 = "全部"
        英雄位置 = (1, 2)  # 云缨: 熟练度排序下第1列第2行 (2026-09-12 实测)
        TimeECHO(f"自定义刷熟练度英雄: {英雄分路} 第{英雄位置[0]}列第{英雄位置[1]}行")
        分路表 = {"全部": (-0.4427, -0.26), "对抗": (-0.3161, -0.26), "打野": (-0.1693, -0.26), "中路": (-0.0224, -0.26), "发育": (0.1302, -0.26), "游走": (0.276, -0.26)}
        # 英雄网格公式: 第i列第j行 = (-0.4579+0.0958*(i-1), -0.1819+0.1163*(j-1))
        self.Tool.cal_record_pos(分路表[英雄分路], self.移动端.resolution, "参战英雄线路", savepos=True)
        self.Tool.cal_record_pos((-0.4579+0.0958*(英雄位置[0]-1), -0.1819+0.1163*(英雄位置[1]-1)), self.移动端.resolution, "参战英雄头像", savepos=True)
        # 旧坐标网格兜底变量（备战英雄不是 WZRY.0.运行模式.txt 里的“备用英雄”）
        self.Tool.cal_record_pos((-0.4579+0.0958*(英雄位置[0]-1), -0.1819+0.1163*(英雄位置[1]-1)), self.移动端.resolution, "备战英雄头像", savepos=True)
        self.Tool.cal_record_pos(分路表[英雄分路], self.移动端.resolution, "备战英雄线路", savepos=True)
        return True

    def check_run_status(self):
        if os.path.exists(self.重新登录FILE):
            content = f"[{funs_name()}]失败:存在[{self.重新登录FILE}]"
            TimeECHO(content)
            self.Tool.touch同步文件(self.Tool.独立同步文件, content=content)
        #
        if self.Tool.存在同步文件(self.Tool.独立同步文件):
            content = f"[{funs_name()}]失败:存在[{self.Tool.独立同步文件}]"
            TimeECHO(content)
            return False
        #
        if not connect_status():
            # 尝试连接一下,还不行就同步吧
            self.移动端.连接设备(times=1, timesMax=2)
            if not connect_status():
                content = f"[{funs_name()}]失败:无法connect"
                TimeECHO(content)
                self.创建同步文件(content)
                return False
        #
        return True
    #

    def set_timelimit(self, istep, init, timelimit, nstep, touch同步=False, timekey=None):
        """
        超时返回True
        对战函数相关时: touch同步=True
        只做状态判断时: touch同步=False
        """
        content = f"{fun_name(2)}.运行.{istep}.次"
        timekey = f"{fun_name(2)}" if timekey is None else timekey
        if init:
            self.Tool.timelimit(timekey=timekey, limit=timelimit, init=True)
        elif self.Tool.timelimit(timekey=timekey, limit=timelimit, init=False) or istep > nstep:
            content = f"{content}...........超时"
            if touch同步:
                self.创建同步文件(content)
            else:
                TimeECHO(content)
            return True
        TimeECHO(f"{fun_name(1)}: "+content)
        return False
    #

    def 重启APP_acce(self, sleeptime=0):
        # 不用旧版 APPOB.重启APP：它打开游戏后会无条件 sleep 120 秒。
        # 关闭/打开各自已有固定等待，后续由状态机按实际登录页出现时机继续。
        TimeECHO("重启APP中")
        self.APPOB.关闭APP()
        if sleeptime and sleeptime > 0:
            sleep(sleeptime)
        self.APPOB.打开APP()
        self.当前界面 = "登录界面"
        self.Tool.timelimit(timekey="当前界面", limit=60*2, init=True)
        return True
    #

    def 重启并登录(self, sleeptime=0):
        bakstate = self.当前状态
        self.当前状态 = "重新启动"
        self.重启APP_acce(sleeptime=sleeptime)
        if self.快速登录到大厅():
            self.当前界面 = "大厅中"
            result = True
        else:
            TimeECHO("快速重进大厅未完成，进入旧版兼容登录流程")
            result = self.登录游戏()
        self.当前状态 = bakstate
        return result
    #

    def 创建同步文件(self, content=""):
        """
        * 单账号遇到问题时,创建恢复标记，而不是在当前位置继续硬跑
        * 主循环检测到恢复标记后会重新初始化设备、APP和登录状态
        """
        content = f"{fun_name(2)}:{content}" if len(content) > 0 else f"{funs_name()}.创建同步文件"
        TimeECHO(content)
        self.Tool.touch同步文件(self.Tool.独立同步文件, content=content)
        return True

# 开始运行

    # 局与局之间的分隔线长度(字符数)。想更宽/更窄就改这个数;
    # 注意别超过命令窗口宽度, 否则会自动折行, 反而更乱。
    # (实际画线时会再按命令窗口宽度自动缩短, 这里相当于"上限")
    对局分隔线宽 = 100

    def 取分隔线宽(self):
        """分隔线实际画多长: 以 对局分隔线宽 为上限, 再按命令窗口宽度收窄, 避免折行。"""
        上限 = int(getattr(self, "对局分隔线宽", 100))
        try:
            # TimeECHO 每行前面会加 "[09-16 19:46:33]0>" 这种时间戳(约 18 列), 要留出空间
            列 = shutil.get_terminal_size((上限 + 22, 25)).columns
        except Exception:
            列 = 上限 + 22
        return max(50, min(上限, 列 - 22))
    #

    def 读取命令文件(self, 文件名):
        """
        读"按行当 Python 代码执行"的配置文件(WZRY.*.运行模式.txt 等), 并去掉行首的 UTF-8 BOM。

        为什么需要: 记事本"另存为 UTF-8"会在文件开头写 BOM, 而 BOM 会让第一行不再被当成
        注释(# 前面多了个不可见字符) -> exec 报 "SyntaxError: invalid character in identifier",
        而且**每一局都会刷一次这段报错**, 很吵。这里统一去掉。
        """
        内容 = self.Tool.readfile(文件名)
        if isinstance(内容, str):
            内容 = 内容.splitlines()
        return [行.lstrip("\ufeff") for 行 in 内容]
    #

    def 记录对局统计(self, 本局用时秒, 对战模式=""):
        """
        每打完一局, 把简单统计写入 runtime/循环统计.txt。
        只统计"本次启动打了多少局", 不做跨启动的累计, 避免看不懂。
        """
        try:
            局数 = int(getattr(self, "本次启动对局数", 0))
            已用时秒 = float(getattr(self, "_本次已用秒数", 0)) + float(本局用时秒)
            self._本次已用秒数 = 已用时秒
            平均秒 = 已用时秒 / 局数 if 局数 > 0 else 0
            内容 = (
                "autowzry 循环统计\n"
                f"更新时间  : {time.strftime('%Y-%m-%d %H:%M:%S')}\n"
                f"启动时间  : {time.strftime('%H:%M', time.localtime(getattr(self, '本次启动时间', time.time())))}\n"
                f"已打局数  : {局数} 局   (本次启动)\n"
                f"本局用时  : {本局用时秒/60:.1f} 分钟   [{对战模式}]\n"
                f"平均每局  : {平均秒/60:.1f} 分钟\n"
                f"已运行    : {已用时秒/60:.0f} 分钟\n"
            )
            try:
                路径 = os.path.join(RUNTIME_DIR, "循环统计.txt")
                with open(路径, "w", encoding="utf-8") as f:
                    f.write(内容)
            except Exception as e:
                TimeECHO(f"写 循环统计.txt 失败(不影响运行): {e}")
        except Exception as e:
            TimeECHO(f"记录对局统计失败(不影响运行): {e}")
        return True
    #

    def 进行人机匹配对战循环(self):
        # 初始化
        if not self.check_run_status():
            return
        # 每局重置闪退计数(用于"本局闪退次数过多就停止"的保护)
        self.Tool.var_dict["运行参数.本局闪退次数"] = 0
        # 本局计时 + 序号(本次启动第几局, 每次启动从 1 开始)
        self._本局开始时间 = time.time()
        self.本次启动对局数 = int(getattr(self, "本次启动对局数", 0)) + 1
        # ---- 局与局之间的分隔 ------------------------------------------------
        # 开始用双线(═)+●, 结束用单线(─)+■: 一眼能看出"上面那坨日志属于哪一局"。
        # 只用 GBK 里有的字符(═ ─ ● ■), 免得控制台编码不支持、变成乱码或直接报错。
        启动时间戳 = getattr(self, "本次启动时间", time.time())
        已运行分钟 = (time.time() - 启动时间戳) / 60
        已运行文本 = f"{已运行分钟:.0f} 分钟" if 已运行分钟 >= 1 else "不足 1 分钟"
        线宽 = self.取分隔线宽()
        TimeECHO("")
        TimeECHO("═" * 线宽)
        TimeECHO(f"  ●  第 {self.本次启动对局数} 局  开始"
                 f"        本次启动 {time.strftime('%H:%M', time.localtime(启动时间戳))}"
                 f"  ·  已运行 {已运行文本}")
        TimeECHO("═" * 线宽)
        # 进入房间
        self.进入人机匹配房间()
        # 进行对战
        self.进行人机匹配()
        # 结束对战
        self.结束人机匹配()
        # 统计本局
        本局用时 = time.time() - self._本局开始时间
        共运行分钟 = (time.time() - 启动时间戳) / 60
        TimeECHO("─" * 线宽)
        TimeECHO(f"  ■  第 {self.本次启动对局数} 局  结束"
                 f"        本局用时 {本局用时/60:.1f} 分钟"
                 f"  ·  已打 {self.本次启动对局数} 局"
                 f"  ·  共运行 {共运行分钟:.0f} 分钟")
        TimeECHO("─" * 线宽)
        TimeECHO("")
        self.记录对局统计(本局用时, self.对战模式)
        #
        self.Tool.clean文件()
        #

    def END(self, content=""):
        """
        # 立刻结束本进程
        """
        TimeECHO(f"立刻结束程序END.{content}")
        stop_file = getattr(getattr(self, "Tool", None), "stopfile", None)
        关闭游戏 = should_close_game(
            stop_file,
            configured=bool(getattr(self, "停止时关闭游戏", False)),
        )
        if 关闭游戏:
            TimeECHO("按设置关闭游戏并断开设备")
            self.APPOB.关闭APP()
            self.移动端.关闭设备()
        else:
            TimeECHO("仅退出脚本，保留游戏与模拟器运行")
        return
    #

    def RUN(self):  # 程序入口
        # 修复JAVACAP截图方向: minicap不支持时javacap返回竖屏, 需旋转为横屏
        try:
            _orig_snap = G.DEVICE.snapshot
            def _fixed_snap(*args, **kwargs):
                screen = _orig_snap(*args, **kwargs)
                if screen is not None and hasattr(screen, 'shape'):
                    h, w = screen.shape[:2]
                    if h > w:  # 竖屏, 需旋转90度
                        import cv2
                        screen = cv2.rotate(screen, cv2.ROTATE_90_CLOCKWISE)
                return screen
            G.DEVICE.snapshot = _fixed_snap
            TimeECHO("已修复截图方向(JAVACAP横屏补丁)")
        except Exception as e:
            TimeECHO(f"截图方向补丁失败: {e}")

        while True:
            self.当前状态 = "状态检查"
            # ------------------------------------------------------------------------------
            # 检测是否出现控制冲突,双脚本情况
            if self.myPID != self.Tool.readfile(self.WZRYPIDFILE)[0].strip():
                content = f"本次运行PID[{self.myPID}]不同于[{self.WZRYPIDFILE}],退出中....."
                TimeErr(content)
                return True
            # ------------------------------------------------------------------------------
            # 修正分辨率, 避免某些模拟器返回的分辨率不对
            if self.移动端.resolution[0] < self.移动端.resolution[1]:
                TimeECHO("=>"*20)
                TimeECHO(f"⚠️ 警告: 分辨率 ({self.移动端.resolution}) 不符合 (宽, 高) 格式，已进行修正...")
                self.移动端.resolution = (max(self.移动端.resolution), min(self.移动端.resolution))
                TimeECHO("<="*20)
            # ------------------------------------------------------------------------------
            run_class_command(self=self, command=self.读取命令文件(self.调试文件FILE))
            # ------------------------------------------------------------------------------
            # >>> 设备状态调整
            if self.Tool.stopnow():
                return self.END("循环前, Tool检测到终止文件")
            if getattr(self, "_健康系统触发停止", False):
                return self.END("检测到健康系统强制休息，脚本已停止，请稍后手动启动")
            if self.健康系统_常用命令():
                return self.END("检测到健康系统强制休息，脚本已停止，请稍后手动启动")
            # ------------------------------------------------------------------------------
            # ------------------------------------------------------------------------------
            # 健康系统禁赛、系统卡住、连接失败等原因导致check_run_status不通过，这里统一处理
            if self.Tool.存在同步文件():
                self.图片 = wzry_figure(Tool=self.Tool)
            if not self.check_run_status():
                #
                if not connect_status():
                    self.移动端.连接设备()
                if not touch((1, 1)):
                    content = f"RUN(): 无法触摸屏幕"
                    TimeErr(content)
                    self.移动端.重启重连设备(10)
                #
                if not connect_status(times=2):
                    TimeErr("连接不上设备. 退出")
                    return True
                #
                content = "".join(str(x) for x in self.Tool.readfile(self.Tool.独立同步文件))
                TimeECHO(f"开始处理恢复标记,原因:{content}")
                self.Tool.removefile(self.Tool.独立同步文件)
                if "健康系统" in content:
                    self._健康系统触发停止 = True
                    return self.END("检测到健康系统强制休息，脚本已停止，请稍后手动启动")
                self.APPOB.关闭APP()
                TimeECHO("单账号设备重置完成")
                #
                # 检测账号登录状况
                if os.path.exists(self.重新登录FILE):
                    content = f"存在{self.重新登录FILE}"
                    TimeECHO(content)
                    if not self.内置循环:
                        TimeECHO("非内置循环, 结束脚本")
                        return self.END(content=content)
                    TimeECHO("登录标记仍存在，尝试重新登录")
                self.重启并登录()
                if getattr(self, "_健康系统触发停止", False):
                    return self.END("检测到健康系统强制休息，脚本已停止，请稍后手动启动")
                if not self.check_run_status():
                    sleep(20)
                    continue
            if self.Tool.stopnow():
                return self.END("对战前, Tool检测到终止文件")

            # ------------------------------------------------------------------------------
            # 设置默认对战参数
            self.runstep = self.runstep+1
            self.jinristep = self.jinristep+1
            self.对战模式 = "5v5匹配"
            self.标准模式 = False
            self.青铜段位 = self.Tool.var_dict["运行参数.青铜段位"]
            self.选择英雄 = True
            self.自动选择英雄 = True
            self.触摸对战 = os.path.exists(self.触摸对战FILE)
            self.对战结束返回房间 = True
            # 读入自定义对战参数
            # 若希望进行自动调整分路和设置触摸对战等参数，可以将相关指令添加到"self.运行模式FILE"
            run_class_command(self=self, command=self.读取命令文件(self.运行模式FILE))
            # 人机难度(1~5)是权威设置: 只有难度1(倔强青铜)没有次数限制, 其余按"星耀次数限制"处理
            self.青铜段位 = (int(getattr(self, "人机难度", 1)) == 1)
            # 当不存在self.运行模式FILE时, 向用户发出警告, 建议相关需要的指令添加到self.运行模式FILE
            if not os.path.exists(self.运行模式FILE):
                TimeECHO(f"==="*20)
                TimeECHO(f"不存在[{self.运行模式FILE}]文件, 将采用默认的方式运行.")
                TimeECHO(f"如果使用Pycharm等IDE,需切换运行目录到[{self.运行模式FILE}]所在目录.")
                TimeECHO(f">>>"*20)
                TimeECHO(f"默认运行逻辑为:优先进行星耀快速对战, 再星耀达到上限后自动转为青铜模式, 并持续对战到凌晨.")
                TimeECHO(f"当前版本仅保留 5v5 人机刷熟练度功能")
                TimeECHO(f"<<<"*20)
            # ------------------------------------------------------------------------------
            # 下面就是正常的循环流程了
            self.当前状态 = "状态检查"
            if not self.check_run_status():
                continue
            # ------------------------------------------------------------------------------
            # 不再按每日时段自动停止或夜间休眠；仅响应用户的停止请求和真正的异常恢复。
            # ------------------------------------------------------------------------------
            # 运行前统一变量
            self.Tool.var_dict["运行参数.runstep"] = self.runstep
            self.Tool.save_dict(self.Tool.var_dict, self.dictfile)
            TimeECHO(f"运行次数{self.runstep}|今日步数{self.jinristep}")
            # ------------------------------------------------------------------------------
            # 第一次运行, 如果APP不在前台,则直接重启
            if self.jinristep == 1 and not self.APPOB.前台APP(0):
                self.重启并登录(5)
            # ------------------------------------------------------------------------------
            # 校验运行状态
            if self.Tool.存在同步文件():
                TimeECHO("准备进入战斗循环中遇到同步文件返回")
                continue
            # ------------------------------------------------------------------------------
            # 确保程序没有闪退
            if not self.APPOB.前台APP(2):
                content = "无法打开游戏, 可能闪退"
                self.创建同步文件(content)
                continue
            # ------------------------------------------------------------------------------
            # 当前版本只保留 5v5 人机匹配
            if self.对战模式 != "5v5匹配":
                TimeECHO(f"当前版本仅支持 5v5匹配，检测到不支持的配置[{self.对战模式}]，正在退出程序")
                return
            #
            if self.触摸对战 and not self.青铜段位:
                TimeECHO(f"警告: 不建议星耀难度开启TOUCH模式")
            if not self.青铜段位 and self.Tool.var_dict["运行参数.青铜段位"]:
                TimeECHO(f"警告: 检测到对战达到星耀对战上限, 但仍将依据 self.青铜段位 = {self.青铜段位} 尝试进行星耀对战")
            # ------------------------------------------------------------------------------
            # 此处开始记录本步的计算参数，此参数目前的功能只用于判断前后两步的计算参数差异
            # 后续程序的控制，仍采用 self.触摸对战等参数
            self.构建循环参数(self.本循环参数)
            self.本循环参数.printinfo()
            # 重置本局计时
            self.上循环参数.printtime(init=True)
            # 这里判断和之前的对战是否相同,不同则直接则进行大厅后重新开始
            if not self.本循环参数.compare(self.上循环参数):
                TimeECHO(f"上步计算参数不同,回到大厅重新初始化")
                self.图片 = wzry_figure(Tool=self.Tool)
                if not self.判断大厅中(acce=False):
                    if self.jinristep == 1:
                        if self.判断房间中():
                            TimeECHO(f"第一局用户已进入房间, 则不返回大厅")
                        else:
                            self.进入大厅()
                    else:
                        self.进入大厅()
            if getattr(self, "_健康系统触发停止", False):
                return self.END("检测到健康系统强制休息，脚本已停止，请稍后手动启动")
            # ------------------------------------------------------------------------------
            # 开始对局
            self.当前状态 = "对战状态"
            self.进行人机匹配对战循环()
            if getattr(self, "_健康系统触发停止", False):
                return self.END("检测到健康系统强制休息，脚本已停止，请稍后手动启动")
            # ------------------------------------------------------------------------------
            # 如果计算过程中对参数进行了更改，这里可以记录最新的参数
            self.构建循环参数(self.上循环参数)
            self.上循环参数.printtime()
            # ------------------------------------------------------------------------------
            if not self.check_run_status():
                TimeECHO("战斗结束,check_run_status失败,返回")
                continue
            if self.移动端.实体终端 and self.Tool.timelimit("休息手机", limit=60*60, init=False):
                TimeECHO("实体终端,休息设备")
                # self.APPOB.关闭APP()
                sleep(60*2)


def main():
    # 如果使用vscode等IDE运行此脚本
    # 在此处指定config_file=config文件
    config_file = ""
    if len(sys.argv) > 1:
        config_file = str(sys.argv[1])
        if not os.path.exists(config_file):
            TimeECHO(f"不存在{config_file},请检查文件是否存在、文件名是否正确以及yaml.txt等错误拓展名")
            exit()
    else:
        TimeECHO("未指定config文件")
        TimeECHO("生成位置: configs/config.example.yaml")
        TimeECHO("请复制为: configs/config.win.yaml")
        TimeECHO("按照实际情况修改: configs/config.win.yaml")
        TimeECHO(f"运行: {sys.argv[0]} configs/config.win.yaml")
        var_dict = {}
        var_dict["mynode"] = 0
        var_dict["LINK_dict"] = {0: "Android:///127.0.0.1:5555"}
        os.makedirs(CONFIG_DIR, exist_ok=True)
        save_yaml(var_dict, os.path.join(CONFIG_DIR, "config.example.yaml"))
    # task_manager = TaskManager(config_file, None, None)
    task_manager = TaskManager(config_file, wzry_task, 'RUN')
    try:
        task_manager.execute()
    except KeyboardInterrupt:
        pass
        TimeECHO("Caught KeyboardInterrupt, terminating processes.")
    finally:
        # 这条命令用于调试寻找错误原因
        traceback.print_exc()
        # 这里可以放置清理代码
        TimeECHO("Cleaning up and exiting.")
        # sys.exit()  # 确保程序退出
    # 后面不能再跟其他指令，特别是exit()
    # 后面的命令会与task_manager.execute()中的多进程同时执行


if __name__ == "__main__":
    main()
