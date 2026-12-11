> MCP01双重音量修正：按USB单元识别PCM,1总音量，写入时将同单元PCM,0声道归一化。见[音量说明](VISIBOT_VOLUME.md)。

# 配置说明

> 2026-12-02：新增网页与小程序音箱音量控制，支持实际回读和 0–100% 调节，接口与部署见[音量控制](VISIBOT_VOLUME.md)。

配置生成器 `scripts/init_config.py` 是新安装入口。生成结果是私有文件，不是示例公开配置。Pi HTTP中继地址仅接受Tailscale网段（运行时另允许回环），生成器不会接受普通RFC1918局域网HTTP地址。`.env`、`*.env`、数据库、密钥、模型、照片和 `config-local/` 已列入 `.gitignore`。默认数据位置如下：

| 主机 | 配置 | 状态 |
|---|---|---|
| 服务器 | `/etc/airforce-bot/server.env`、`cloud.env`、`devices.json` | `/var/lib/airforce-bot-server/` |
| 树莓派 | `/etc/airforce-bot/pi.env` | `/var/lib/airforce-bot-pi/` |

Env使用一行一个 `KEY=value`；复杂值可加引号。不要依赖shell展开、命令替换或其他变量插值。systemd从EnvironmentFile读取，手动入口也支持 `--env`。同名变量在手动load_env后以文件内容为准。

## 四类凭证

| 凭证 | 使用者 | 作用/相等关系 |
|---|---|---|
| 用户连接密码 | 网页用户、小程序记住连接或首次微信绑定 | 服务器凭证库仅存摘要；小程序记住模式在本机保存原凭证，可清除；与用户/设备授权关联 |
| 设备令牌 | 公共中继、Pi语音、Pi owner | server的 `VISION_RELAY_CAMERA_TOKEN` = Pi的 `VISION_WEB_TOKEN` = `VISIBOT_SPEECH_TOKEN` |
| 视觉网关令牌 | Pi与服务器私有视觉网关 | cloud的 `VISIBOT_CLOUD_GATEWAY_TOKEN` = Pi的 `VISION_CLOUD_GATEWAY_TOKEN` |
| 供应商API密钥 / 微信AppSecret | 仅服务器 | 不放Pi、小程序、前端或Git |

不要把用户连接密码拿去访问私有视觉网关，也不要给普通用户设备令牌。

## 公共API配置 server.env

| 变量 | 用途 |
|---|---|
| `PUBLIC_HOST` / `PUBLIC_PORT` | 默认127.0.0.1:9100，外侧由Nginx提供TLS |
| `AIRFORCE_CREDENTIAL_DB` | 独立用户凭证SQLite文件 |
| `VISION_DEVICES_FILE` | 0600的设备授权JSON |
| `VISION_RELAY_CAMERA_TOKEN` | 由devices.json的token_env间接引用，不写进JSON |
| `VISIBOT_MP_STATE_DIR` | 微信绑定、会话和加密密钥目录 |
| `VISIBOT_ASR_BASE_URL` / `VISIBOT_ASR_API_KEY` | 必须提供 `/tools/asr` 的真实服务 |
| `VISIBOT_TTS_BASE_URL` / `VISIBOT_TTS_API_KEY` | 必须提供 `/tools/tts` 的真实服务 |
| `VISIBOT_TTS_BACKEND` | 本发行版支持 `deepseek` 合同 |
| `VISIBOT_TTS_VOICE_ID` / `VISIBOT_TTS_SPEED` | tide或stella；保音高变速0.75～1.5，默认生成配置1.25 |
| `VISIBOT_INTENT_BASE_URL` / `API_KEY` / `MODEL` | 这里的后两项完整前缀均为VISIBOT_INTENT_；配置聊天兼容的目标解析服务 |
| `VISIBOT_WECHAT_APP_ID` / `VISIBOT_WECHAT_APP_SECRET` | 微信code会话/绑定及通知流程需要；记住连接的凭证鉴权不依赖Secret。正式小程序仍需自己的AppID与合法域名；Secret只在服务器 |

示例域名不是能力保证。ASR请求为multipart `file` WAV，响应需含 `text`、`request_id`、`duration_ms`；TTS请求为 `{text,voice_id,format:"wav",filter_markdown:false}`，响应为完整PCM WAV，经过ffmpeg标准化。目标解析请求使用 `/v1/chat/completions`（base已以/v1结尾时只追加/chat/completions），需配置真实可用模型。不能用仅支持普通聊天的网关代替语音服务。

可选微信订阅：`VISIBOT_WECHAT_TEMPLATE_ID`、`VISIBOT_WECHAT_TEMPLATE_FIELDS`。模板字段需按 `server/vision_mp.py` 的 `notification_config` 合同设置；未配置默认不发送通知，不影响手动查看结果。

`devices.json` 例子（示例没有密钥）：

```json
{"camera":{"base_url":"http://100.64.0.10:8765","token_env":"VISION_RELAY_CAMERA_TOKEN","students":["operator1"]}}
```

`student_id`/`students` 是兼容协议字段，这里表示用户ID/允许使用设备的用户列表；`parent_credential` 表示用户连接密码，`parent` 表示操作员角色。服务器没有额外业务进程要求。用户编号本身不提供权限。

## 私有视觉网关 cloud.env

| 变量 | 用途 |
|---|---|
| `VISIBOT_CLOUD_HOST` / `PORT` | 服务器私网IP与19101 |
| `VISIBOT_CLOUD_ENABLED` | 1才启用在线模型 |
| `VISIBOT_CLOUD_GATEWAY_TOKEN` | 私网接口Bearer鉴权 |
| `VISIBOT_CLOUD_BASE_URL` / `MODEL` / `API_KEY` | 三项完整前缀均为VISIBOT_CLOUD_，填写主视觉模型 |
| `VISIBOT_CLOUD_FALLBACK_BASE_URL` / `MODEL` / `API_KEY` | 三项完整前缀均为VISIBOT_CLOUD_FALLBACK_，可选备用视觉模型 |
| `VISIBOT_CLOUD_TIMEOUT` | 每供应商请求预算，生成配置12秒，限制1～20秒 |

视觉供应商地址必须HTTPS，接受聊天格式图片与JSON输出。主服务失败且备用三项完整时调用备用；都失败明确报错，不返回假目标，也不自动切本地模型。`/health` 的configured仅表示配置完整，不是实时付费调用验证。

## Pi配置 pi.env

| 变量 | 用途 |
|---|---|
| `VISION_WEB_HOST` / `VISION_WEB_PORT` | Pi私网IP:8765 |
| `VISION_OWNER_URL` | 语音进程访问唯一owner的根地址，须与真实监听匹配 |
| `VISION_UNIFIED_CONTROL` | 必须为1，启用统一任务与硬件所有权 |
| `VISION_DEVICE_ID` / `VISION_WEB_TOKEN` | 和服务器devices.json及设备令牌一致 |
| `VISION_TASK_DB` / `VISION_IMAGE_DIR` | 任务库/图片目录 |
| `VISION_BASE_DIR` / `VISION_SERIAL` | 厂商库目录与真实UART设备 |
| `VISION_PYTHON` | 默认系统Python，运行相机与硬件子进程 |
| `VISION_CLOUD_GATEWAY_URL` / `TOKEN` | 后项完整名VISION_CLOUD_GATEWAY_TOKEN；对应私有网关 |
| `VISIBOT_SPEECH_URL` | 形如 `https://域名/api/vision/devices/camera`，**不带末尾/speech** |
| `VISIBOT_SPEECH_TOKEN` | 设备令牌，不是用户密码 |
| `VOSK_ZH_PATH` | 中文唤醒模型目录 |
| `CAPTURE_DEVICE` / `PLAYBACK_DEVICE` | ALSA设备名，MCP01只是默认示例 |
| `MIC_GAIN` / `VAD_THRESHOLD` | 输入增益与语音活动阈值，先检查真实收音再调 |
| `VISIBOT_PROMPT_CACHE` | 已安装的固定提示音缓存 |

`STATE_DIRECTORY` 由模板和systemd保持一致。中位 `vision-home.json`、安全范围/标定、灯光 `vision-light-profile.json`、媒体密钥都在状态目录中；不可由别的设备快照替换。照片和日志可能包含私人内容，发布时排除整个状态目录。

语音窗口固定为20秒；刷新邀请为120秒，仅放行刷新口令，不放行任意新任务。唤醒词图复用 `VOSK_ZH_PATH`，无需新模型。刷新真实位置须显式配置 `VISION_STARTUP_CHECK=pan_tilt_feedback` 并保留本设备的范围和中位；未配置不能靠刷新伪造就绪。详见[口令核对](VISIBOT_KEYWORD_WAKE.md)及[刷新/空闲收尾](VISIBOT_REFRESH.md)。


## 开机自动准备

已核实的 PT 云台可启用 `VISION_STARTUP_CHECK=pan_tilt_feedback`，重启后自动读取实际角度并校验已保存范围，通过后直接对话。首次安装仍须设置范围；不自动运动或恢复旧任务。配置、`startup_check` 字段及部署步骤见[开机自检](VISIBOT_STARTUP.md)。
