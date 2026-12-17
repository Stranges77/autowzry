# configs

本目录保存运行配置模板。实际配置不提交到 Git。

首次使用时复制示例文件：

```powershell
Copy-Item config.example.yaml config.win.yaml
Copy-Item WZRY.0.运行模式.example.txt WZRY.0.运行模式.txt
```

- `config.win.yaml`：ADB 设备和日志路径
- `WZRY.0.运行模式.txt`：目标英雄、人机难度和运行参数
- `WZRY.图片更新.txt`：可选的本地模板覆盖指令
- `WZRY.TOUCH.txt`：可选的触摸对战开关
