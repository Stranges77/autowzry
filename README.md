# autowzry

一个面向 Windows + MuMu 模拟器的 5v5 人机刷英雄熟练度工具，提供源码运行和 PySide6 可视化启动器。

## 当前功能

- 单账号、单模拟器运行
- 5v5 人机快速/标准模式
- 5 档人机难度，默认倔强青铜
- 通过英雄卡片模板定位并选择指定英雄
- 自动切换“英雄名称”默认排序
- 处理分路冲突弹窗
- 对局、结算、返回房间和闪退恢复
- 局数、耗时和 `循环统计.txt`
- PySide6 图形界面
  - 开始循环 / 只跑一局
  - 打完本局后停止
  - 立即强制停止
  - 模拟器连接、设备列表和画面预览
  - 英雄搜索、难度选择和新增英雄卡片
  - 实时状态卡片和日志过滤

项目当前只维护 5v5 人机流程，不包含多账号组队、排位、娱乐模式和自动礼包功能。

## 来源与致谢

本项目的核心自动化思路和早期实现参考并致谢：

- [cndaqiang/autowzry](https://github.com/cndaqiang/autowzry)
- [cndaqiang/airtest_mobileauto](https://github.com/cndaqiang/airtest_mobileauto)
- [Airtest Project](https://github.com/AirtestProject)

本仓库是独立维护版本，不代表原作者，也不是原作者官方发布渠道。原项目采用 GNU GPL v3.0，本项目继续遵守该协议并保留 [LICENSE](LICENSE)。

`tools/adb` 中的 Windows ADB 文件来自 Android SDK Platform Tools，采用 Apache License 2.0，许可说明见 `tools/adb/LICENSE.txt`。

## 运行环境

- Windows 10/11
- MuMu 模拟器，ADB 地址通常为 `127.0.0.1:5555`
- 自动化环境：Python 3.8 + `airtest-mobileauto`
- 图形界面：Python 3.13 + PySide6（使用独立 `.gui-venv`）

当前自动化核心和 GUI 使用不同 Python 环境，互不影响。

## 快速开始

### 1. 安装自动化依赖

在项目目录执行：

```powershell
python -m pip install "airtest-mobileauto>=2.1.8.3"
```

默认会自动查找 Python 3.8。也可以通过环境变量指定：

```powershell
$env:AUTOWZRY_PYTHON = "C:\Path\To\Python38\python.exe"
```

### 2. 安装 GUI 环境

首次双击：

```text
安装-可视化界面环境.bat
```

它会在项目目录创建 `.gui-venv` 并安装 `gui/requirements.txt` 中的依赖。

### 3. 启动

双击：

```text
启动-可视化界面.bat
```

也可以直接运行命令：

```powershell
python wzry.py config.win.yaml
python tools/run_one_match.py
```

完整操作说明见 [使用说明.md](使用说明.md)。

## 配置

首次运行前，将示例文件复制为实际配置：

```text
config.example.yaml          -> config.win.yaml
WZRY.0.运行模式.example.txt  -> WZRY.0.运行模式.txt
gui/gui_config.example.json  -> gui/gui_config.json
```

真实配置、日志、坐标缓存和统计文件都已加入 `.gitignore`，不会上传到仓库。

常用配置：

```text
self.刷熟练度英雄 = "云缨"
self.人机难度 = 1
self.停止时关闭游戏 = False
```

换英雄也可以直接使用 GUI 的“添加英雄”功能，或运行：

```powershell
python tools/add_hero_card.py --help
```

## 目录结构

```text
.
├── wzry.py                  # 自动化核心
├── stop_policy.py           # 停止脚本时是否关闭游戏的协议
├── gui/                     # PySide6 可视化启动器
├── assets/                  # 模板、英雄卡片和英雄索引
├── tools/                   # 单局、模板验证、添加英雄和 ADB
├── config.example.yaml
├── WZRY.0.运行模式.example.txt
├── 使用说明.md
└── LICENSE
```

## 测试

```powershell
.\.gui-venv\Scripts\python.exe -B -m unittest gui.tests.test_core
python -B -m unittest gui.tests.test_core
```

GUI 冒烟测试位于 `gui/tests/`。

## 安全与使用限制

- 本项目只做屏幕识别和模拟触摸，不读取或修改游戏数据。
- 项目仅供研究和学习使用。
- 请遵守游戏服务协议和当地法律法规。
- 游戏版本更新可能导致模板失效，需要通过 `tools/match_now.py` 重新验证或更新模板。
