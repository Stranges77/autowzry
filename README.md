# autowzry · 王者荣耀 5v5 人机熟练度循环工具

> PC 模拟器内的 **王者荣耀 5v5 峡谷人机熟练度循环工具**（图像识别 / 模板匹配方案）
>
> Version: **v1.0.0** ｜ License: **GPL-3.0-or-later** ｜ 更新记录见 [CHANGELOG.md](CHANGELOG.md)

通过 ADB 截图、OpenCV 模板匹配和模拟触摸，在本地 MuMu 模拟器中完成《王者荣耀》5v5 人机对局的选角、加载、对战、结算与循环。

项目只做本地画面识别与输入模拟，不读取、破解或修改客户端数据。完整的来源声明、合规提示与使用边界见下文。

---

## ⚠️ 免责声明 / 合规提示（使用前必读）

本项目按 **GNU GPL v3.0-or-later** 发布。GPL 允许商业使用和再分发；以下内容是使用风险与合规提示，不改变 GPL 授予的权利。作者不提供商业代练、批量账号或工作室部署支持。

1. 建议将本工具用于**个人学习、技术研究和本地测试**，避免用于代练、批量账号、商业工作室或破坏公平游戏环境；请自行评估使用场景。
2. 本工具通过 ADB 获取**你本人设备或模拟器**的屏幕画面，并通过模拟触摸完成界面操作；不会读取、注入、解密、修改客户端内存、网络数据或游戏文件，也不提供任何绕过安全机制或修改数据的能力。
3. 自动化操作可能违反目标平台用户协议，存在账号风控风险（功能限制、封禁、处罚等），**风险由使用者自行承担**。建议仅在个人账号上低频测试，并自行评估账号风险。
4. 请遵守《网络安全法》《数据安全法》《个人信息保护法》等法律法规及平台规则，不得利用本项目获取他人隐私、干扰其他玩家或破坏公平游戏环境。
5. 本项目与腾讯、天美工作室群及《王者荣耀》官方不存在隶属、授权、合作或背书关系；《王者荣耀》及相关名称、角色、画面、商标和其他知识产权归其权利人所有。使用本项目可能涉及《腾讯游戏许可及服务协议》，请以[官方协议](https://game.qq.com/contract.shtml)为准。
6. 作者不对使用本工具造成的任何直接或间接损失负责。完整开源条款见 [LICENSE](LICENSE)。

---

## 功能

- 单账号、单模拟器循环运行
- 5v5 人机快速 / 标准模式
- 五档人机难度，默认倔强青铜
- 通过英雄卡片模板查找并选择指定英雄
- 英雄关键字即时候选（不自动改写输入），异体字/误写会在候选框提示正式名称
- 检测到健康系统强制休息时停止脚本，不自动重试
- 可选备用英雄：目标英雄选择失败时自动切换
- 自动切回“英雄名称”默认排序
- 处理分路冲突弹窗
- 对局、结算、返回房间和异常恢复
- 当前版冷启动登录与大厅活动弹窗清理
- 每局耗时与循环统计
- PySide6 可视化启动器
  - 开始循环 / 只跑一局
  - 等待本局结束 / 立即强制停止
  - 模拟器连接、在线设备和画面预览
  - 目标/备用英雄搜索、难度选择和新增英雄卡片
  - 实时状态卡片与关键日志过滤

当前版本只保留 5v5 人机熟练度循环，不按局数或时段自动停止；不包含多账号组队、排位、娱乐玩法或自动礼包功能。

## 工作原理

```text
MuMu 模拟器 / Android 设备
          │  ADB screencap
          ▼
图像模板匹配（OpenCV）
          │  大厅 / 房间 / 选角 / 对战 / 结算
          ▼
状态机与操作决策
          │  ADB 模拟触摸
          ▼
循环执行 → 日志 / 状态 / 统计 / 可视化界面
```

选角阶段使用 `assets/hero_<英雄名>.png` 在英雄列表中定位目标卡片，并按多尺度模板匹配处理排序和分辨率差异。

## 目录结构

```text
autowzry/
├── 启动-可视化界面.bat          # 一键打开 GUI
├── 安装-可视化界面环境.bat      # 创建 .gui-venv 并安装界面依赖
├── wzry.py                     # 自动化核心
├── stop_policy.py              # 停止时是否关闭游戏的策略
├── version.py                  # 版本日期
├── configs/
│   ├── config.example.yaml
│   └── WZRY.0.运行模式.example.txt
├── docs/
│   └── 使用说明.md
├── assets/                     # 模板图片、英雄卡片和 CSV 索引
├── gui/                        # PySide6 可视化启动器
├── tools/                      # 单局入口、模板验证、添加英雄和 ADB
├── runtime/                    # 日志、缓存、截图和统计（不入库）
├── .github/workflows/tests.yml
├── pyproject.toml
├── CHANGELOG.md
├── README.md
└── LICENSE
```

实际配置和 `runtime/` 输出均已加入 `.gitignore`，不会提交到仓库。

## 环境要求

| 组件 | 要求 |
|---|---|
| 系统 | Windows 10 / 11 |
| 模拟器 | MuMu，ADB 地址通常为 `127.0.0.1:5555` |
| 自动化环境 | Python 3.8 + `airtest-mobileauto` |
| 图形界面 | Python 3.13 + PySide6，使用独立 `.gui-venv` |
| ADB | 仓库已附带 Windows 版本：`tools/adb/adb.exe` |

## 快速开始

### 1. 安装自动化依赖

在项目目录执行：

```powershell
python -m pip install "airtest-mobileauto>=2.1.8.3"
```

GUI 会自动查找 Python 3.8。也可以手动指定：

```powershell
$env:AUTOWZRY_PYTHON = "C:\Path\To\Python38\python.exe"
```

### 2. 创建本地配置

```powershell
Copy-Item configs\config.example.yaml configs\config.win.yaml
Copy-Item configs\WZRY.0.运行模式.example.txt configs\WZRY.0.运行模式.txt
Copy-Item gui\gui_config.example.json gui\gui_config.json
```

### 3. 安装并启动可视化界面

首次双击：

```text
安装-可视化界面环境.bat
```

之后双击：

```text
启动-可视化界面.bat
```

### 4. 命令行运行

```powershell
python wzry.py configs/config.win.yaml
python tools/run_one_match.py
```

### 5. 自定义图标快捷方式

GUI 会加载 `gui/assets/autowzry.ico`，任务栏和窗口标题栏显示专用图标。Windows 中 `.py` 文件的资源管理器图标由 Python 文件关联决定，不能由脚本单独替换；需要桌面图标时，可生成指向启动器的快捷方式：

```powershell
pwsh -NoProfile -File tools\create_shortcut.ps1 `
  -Target ".\启动-可视化界面.bat" `
  -Destination ".\autowzry.lnk" `
  -Icon ".\gui\assets\autowzry.ico"
```

图标源文件为 `gui/assets/autowzry.svg`，修改后可重新生成 PNG/ICO：

```powershell
.\.gui-venv\Scripts\python.exe -B tools\build_icon.py
```

完整操作教程见 [docs/使用说明.md](docs/使用说明.md)。

## 常用配置

运行模式配置位于 `configs/WZRY.0.运行模式.txt`：

```text
self.刷熟练度英雄 = "云缨"
# 可选：目标英雄选不上时才启用，留空表示不设置
self.备用英雄 = ""
self.人机难度 = 1
self.停止时关闭游戏 = False
```

换英雄也可以通过 GUI 的“添加英雄”完成，或使用：

```powershell
python tools/add_hero_card.py --help
```

## 验证与测试

```powershell
.\.gui-venv\Scripts\python.exe -B -m unittest gui.tests.test_core
python -B -m unittest gui.tests.test_core
```

GUI 冒烟测试位于 `gui/tests/`。

## 项目来源与致谢

本项目的早期自动化思路和部分实现参考并致谢：

- [cndaqiang/autowzry](https://github.com/cndaqiang/autowzry)
- [cndaqiang/airtest_mobileauto](https://github.com/cndaqiang/airtest_mobileauto)
- [Airtest Project](https://github.com/AirtestProject)

本仓库是独立整理与维护版本，不代表原作者，也不是原作者官方发布渠道。原项目与本项目均遵循 GNU GPL v3.0；转载或二次分发时请保留 [LICENSE](LICENSE)、版权声明和来源致谢。

`tools/adb/` 中的 Windows ADB 文件来自 Android SDK Platform Tools，采用 Apache License 2.0，详见 `tools/adb/NOTICE.txt` 与 `tools/adb/LICENSE.txt`。
