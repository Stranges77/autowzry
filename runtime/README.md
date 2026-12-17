# runtime

运行过程中生成的本地文件统一放在这里，不提交到 Git：

- `result.0.txt`：实时运行日志
- `循环统计.txt`：本次启动的对局统计
- `android.var_dict_0.yaml`：坐标缓存
- `cap/`：调试截图和模板验证图片
- `WZRY.*.调试文件.txt` / `WZRY.*.重新登录FILE.txt`：运行状态标记

该目录会在脚本启动时自动创建。
