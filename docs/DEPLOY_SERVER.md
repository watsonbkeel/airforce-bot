# 服务器安装

> 2026-12-02：新增网页与小程序音箱音量控制，支持实际回读和 0–100% 调节，接口与部署见[音量控制](VISIBOT_VOLUME.md)。

适用Ubuntu/Debian、systemd、Python 3.11+。服务器同时运行公共API和私有视觉网关。以下为新机器安装流程；已有安装先阅读本文升级部分，不能覆盖正在使用的状态。所有 `bot.example.com`、`100.64.0.10`、`100.64.0.20` 都是示例，须替换为自己的域名/Pi私网IP/服务器私网IP。

## 1. 安装代码和环境

```bash
sudo apt update
sudo apt install -y git python3 python3-venv ffmpeg nginx
sudo git clone https://github.com/watsonbkeel/airforce-bot.git /opt/airforce-bot
cd /opt/airforce-bot
python3 --version  # 必须 >= 3.11；旧发行版先安装受支持的Python
sudo python3 -m venv .venv
sudo .venv/bin/python -m pip install -r requirements.txt
sudo useradd --system --home-dir /var/lib/airforce-bot-server --shell /usr/sbin/nologin airforce-server
sudo install -d -o airforce-server -g airforce-server -m 0700 /var/lib/airforce-bot-server
sudo install -d -o root -g airforce-server -m 0750 /etc/airforce-bot
```

服务器也保留仓库的 `pi/` 目录：API输入模型、协议和几何辅助函数被双方共用。安装服务器并不启动Pi硬件，也不需要安装Vosk、Picamera2或厂商串口库。

## 2. 一次生成两端配置

在可信管理机的仓库根目录执行，不需要sudo：

```bash
python3 scripts/init_config.py --output config-local \
  --public-url https://bot.example.com \
  --pi-url http://100.64.0.10:8765 --server-ip 100.64.0.20 \
  --user-id operator1 --device-id camera
```

工具拒绝覆盖已有目录；生成随机设备令牌、网关令牌、用户连接密码，并写成0600文件。当前生成器要求Pi使用带端口的Tailscale IPv4 HTTP根地址（100.64.0.0/10），服务器视觉网关IP可用RFC1918私网或Tailscale IPv4，公共域名必须HTTPS。Tailscale承载HTTP时由WireGuard加密。公共中继不接受普通局域网明文HTTP设备地址；纯局域网部署需另外配置设备HTTPS反代及手工配置，不在本快速安装流程内。

生成的文件用途：

| 文件 | 放在哪里 |
|---|---|
| `server.env`、`cloud.env`、`devices.json` | 服务器 `/etc/airforce-bot/` |
| `pi.env` | 仅Pi `/etc/airforce-bot/pi.env` |
| `connection.json` | 管理员保管，用于创建账号和给用户连接信息；不放Web目录 |

通过SSH等安全渠道分发。不要把整个私有配置目录复制到Pi，不要把供应商密钥写入小程序。下面假设需要的配置已安全放在服务器仓库的 `config-local/` 中。

## 3. 填写真实服务配置并建立用户

编辑 `config-local/server.env` 与 `config-local/cloud.env`。必须填入有权限调用的真实服务；配置项和精确接口见[配置说明](CONFIGURATION.md)。语音服务使用 `/tools/asr`、`/tools/tts` 合同，普通聊天兼容地址不代表支持这两个语音接口。视觉模型必须支持图片输入和结构化目标输出。不要凭模型名猜测能力。

```bash
sudo install -o airforce-server -g airforce-server -m 0600 config-local/server.env /etc/airforce-bot/server.env
sudo install -o airforce-server -g airforce-server -m 0600 config-local/cloud.env /etc/airforce-bot/cloud.env
sudo install -o airforce-server -g airforce-server -m 0600 config-local/devices.json /etc/airforce-bot/devices.json
sudo install -o airforce-server -g airforce-server -m 0600 config-local/connection.json /var/lib/airforce-bot-server/connection-import.json
sudo -u airforce-server .venv/bin/python scripts/manage_users.py \
  --db /var/lib/airforce-bot-server/credentials.sqlite3 \
  --from-file /var/lib/airforce-bot-server/connection-import.json
sudo rm /var/lib/airforce-bot-server/connection-import.json
```

将管理员原始 `connection.json` 保存在密码管理器/受保护位置。数据库只保留密码摘要。轮换密码：同一CLI使用 `--user-id operator1` 后交互输入新随机密码；撤销使用 `--revoke operator1`。原密码对应的微信绑定随之失效。添加第二个用户还需把ID加入 `devices.json` 对应的 `students` 数组，再重启公共API加载授权配置。

## 4. 安装服务与TLS反代

先完成Tailscale/私网配置，使服务器具有 `cloud.env` 中的监听IP，否则网关无法绑定该地址。ACL/防火墙只允许服务器访问Pi的8765，Pi访问服务器的19101；公网只开放HTTPS和管理所需端口。

```bash
sudo install -m 0644 deploy/server/airforce-public.service deploy/server/airforce-cloud.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now airforce-public.service airforce-cloud.service
curl --fail http://127.0.0.1:9100/health
sudo systemctl status airforce-public airforce-cloud --no-pager
```

用自己的证书和域名修改 `deploy/server/nginx.conf.example`，将完整server/map配置装到Nginx的http上下文（Debian常用sites-available/sites-enabled）。先获得可信证书，再启用TLS模板；此处不提供或自动签发证书。

```bash
sudo nginx -t
sudo systemctl reload nginx
```

打开 `https://你的域名/vision/`。用户编号、设备编号和连接密码来自 `connection.json`。Pi尚未安装时应显示设备连接失败，不能显示“无目标”或假成功。Nginx不转发 `/internal/`、19101或Pi的直接API；WebSocket的Upgrade和90秒超时须保留。

小程序按[连接说明](../miniprogram/README.md)配置自己的AppID与合法域名。默认记住连接使用用户凭证，不要求微信AppSecret；使用微信code/绑定或通知功能时再配置服务器AppSecret。公共 `/health` 仅检查本服务和凭证数据库，不证明模型、Pi或微信可用。

## 5. 查看日志与升级

```bash
sudo journalctl -u airforce-public -u airforce-cloud -n 100 --no-pager
```

升级前读取当前任务/在途动作，先由用户正常停止或等待完成。记录Git提交，备份 `/etc/airforce-bot` 和 `/var/lib/airforce-bot-server`，SQLite用在线backup接口或在明确维护窗口停本项目服务后复制。拉取审阅过的版本、更新依赖、运行测试，再仅重启发生改动的本项目服务。不要把原环境私有配置覆盖为示例。

回退用备份的代码提交与对应依赖；数据库有新schema时必须评估迁移，不能随意用老代码写新库。媒体签名/微信加密密钥位于服务状态目录，丢失会使已有状态无法解密。不得用空目录覆盖状态目录。

2026-12-11源码新增条件停止字段 `expected_generation`：公共中继使用共享 `pi/visibot.py`，需随Pi同步版本并重启必要的公共API服务。`/api/startup-check`始终只在Pi私网，不能新增公网代理。小程序记住连接不改变原设备授权；发布前核对默认占位域名、正式AppID、合法域名与清除入口。GitHub源码更新不表示已完成现有生产迁移。


## 开机自动准备

已核实的 PT 云台可启用 `VISION_STARTUP_CHECK=pan_tilt_feedback`，重启后自动读取实际角度并校验已保存范围，通过后直接对话。首次安装仍须设置范围；不自动运动或恢复旧任务。配置、`startup_check` 字段及部署步骤见[开机自检](VISIBOT_STARTUP.md)。


### 语音上传恢复（2026-12-02）

ASR 上传由专属 Nginx 路径完整接收后再送入应用，Pi 转写/解析/动态播报复用连接；仅连接失败或明确上传 408 共用最多两次尝试，不重试不确定上传或物理动作。配置、故障区分及验收见[语音上传与连接恢复](VISIBOT_ASR_UPLOAD.md)。
