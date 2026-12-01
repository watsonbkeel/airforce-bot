# 测试与验收

在仓库根目录使用Python 3.11+、Node.js 18+、ffmpeg/ffprobe：

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
PYTHON=.venv/bin/python bash scripts/test_all.sh
```

脚本执行Python编译、pytest、Node内置测试、小程序JavaScript语法及shell语法检查。当前测试包括独立凭证/路由、生成配置与运行时地址一致性、微信身份与撤销、任务代次/租约/交接、单目标/多目标调度、最终照片居中验证、语音重试/回声/旧轮次、预览限流、网页和小程序行为。

测试中的硬件/网络替代件只用于确定性软件验证，不会替代生产供应商。没有真实凭证时运行测试不调用付费服务，不连接USB/云台或移动设备。修复行为先写能复现失败的回归，再实现，再跑完整门禁。测试不能用放松居中/鉴权/超时断言来获取通过。

可单独校验提示音：

```bash
.venv/bin/python scripts/visibot_prompt_pack.py verify --bundle assets/prompts/tide-wake-20261201-v6
```

发布前分层记录：

| 层次 | 验证内容 |
|---|---|
| 软件测试 | 独立源码、协议、错误分支、竞态、页面逻辑 |
| 本地进程 | 使用独立临时数据库启动真实公共API，健康/凭证检查 |
| 真实供应商 | 有效配置下的ASR/TTS、语义、视觉；需明确授权费用和数据发送 |
| 新安装 | 两端systemd、TLS/WSS、网络、文件属主/权限 |
| 实体设备 | USB收放音、相机、云台方向/范围、中位、灯光协议及2秒时长 |
| 微信真机 | 正式AppID、合法域名、首次/自动登录、撤销、预览/操作 |

当前发布实际完成哪些层次，见[发布状态](RELEASE_STATUS.md)，不使用其他版本的测试数字代替本仓库结果。
