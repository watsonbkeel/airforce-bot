> MCP01双重音量修正：按USB单元识别PCM,1总音量，写入时将同单元PCM,0声道归一化。见[音量说明](VISIBOT_VOLUME.md)。

# API与协议

> 2026-12-02：新增网页与小程序音箱音量控制，支持实际回读和 0–100% 调节，接口与部署见[音量控制](VISIBOT_VOLUME.md)。

这是独立防空营长的接口导览；严格字段与范围以 `pi/visibot.py`、`pi/vision_runtime.py` 和各路由输入模型为准。公共服务不开放Swagger和任意内部路径中继。

## 鉴权层

- 公共API：`Authorization: Bearer 用户连接密码或微信会话`，查询 `student_id=用户编号`，设备由路径指定。操作员身份、用户归属和设备授权均要通过。
- Pi：`Authorization: Bearer VISION_WEB_TOKEN`；可带 `X-Vision-Device`，若提供必须与本机一致。更改动作需要 `X-Vision-Client`，同客户端先申请operator。
- 语音专用公共路由：只接受设备令牌，并要求 `X-Vision-Device` 与路径设备匹配；用户/微信会话不能访问供应商语音入口。
- 私有视觉网关：`Authorization: Bearer VISIBOT_CLOUD_GATEWAY_TOKEN`，仅可信私网访问。

请求ID为8～80位字母/数字/下划线/连字符；任务ID、请求ID和控制端ID是不同概念。同一动作重用同一request_id查询幂等结果，不能网络超时后换ID重发。过期请求不得执行；语音还携带轮次信息，旧轮次回调不会覆盖新指令。

## 公共路由

下表P表示 `/api/vision/devices/{device_id}`。除健康/网页/会话建立外，需前述鉴权。

| 方法/路径 | 功能 |
|---|---|
| `GET /health` | 公共服务/凭证库健康，不检查硬件或模型 |
| `GET /vision/`、`WS /vision/ws` | 网页及实时状态/预览 |
| `GET /api/vision/devices`、`GET P/status` | 用户授权设备、设备状态 |
| `POST P/operator` | 申请/续约/释放控制权；takeover必须显式 |
| `GET/POST P/tasks`、`GET P/tasks/{id}` | 列表、创建目标、读取任务；创建不自动运动 |
| `POST P/tasks/{id}/edit`、`/control` | 条件编辑与start/pause/resume/restart/stop/delete等操作 |
| `POST P/tasks/{id}/lease` | 续任务租约，可带expected_generation |
| `POST P/task-handoffs`、`GET P/task-handoffs/{request_id}` | 条件交接旧任务并查询收据 |
| `POST P/commands`、`POST P/stop` | 有效期内手动控制、停止 |
| `POST P/camera`、`POST P/calibration` | 显式相机开关、现场确认范围/标定 |
| `GET P/observation`、`GET P/preview.jpg` | 当前视觉状态/预览 |
| `GET/POST P/references`、`POST P/references/propose` | 参考图及主体选择；图片按合同校验 |
| `POST P/tasks/{id}/confirm` | 明确确认指定候选及任务代次 |
| `GET P/gallery`、`GET P/gallery/groups` | 分页相册、任务轮次分组 |
| `GET P/photos/{name}`、`GET P/assets/{name}` | 授权图像读取 |
| `POST P/media-link`、`GET /vision/media` | 精确对象的五分钟签名链接 |
| `DELETE P/photos/{id}`、`POST P/photos/delete-all` | 删除照片，保留任务事件；活动任务有保护 |
| `GET/POST P/bluetooth` | 蓝牙状态/明确操作；依赖真实系统音频会话 |
| `POST P/speech/asr`、`/tts`、`/intent` | 设备专用语音请求 |

Pi对应任务/控制API一般为 `/api/` + 后缀，实时入口为 `/api/live`。Pi本地额外提供默认中位维护接口 `/api/default-center`，不由公共服务转发；现场人员必须确认当前位置。开启统一控制后旧 `/api/move` 等旧式无request_id动作入口被拒绝。

Pi本地另有 `POST /api/startup-check`：设备鉴权和当前operator均须通过，无活动任务或在途动作，且启用真实PT反馈时才重新自检。只读取反馈，不运动、不亮灯、不改范围或中位；控制端/语音/停止代次变化使迟到结果失效。公共relay不提供该路由，也不扩展其他身份的供应商权限。

## 任务示例

创建一个充电宝目标的正文（创建本身不执行）：

```json
{
  "request_id":"example-create-001",
  "description":"找到一个充电宝并瞄准",
  "target_kind":"other",
  "quantity":"single",
  "target_count":1,
  "match_mode":"category",
  "framing_version":2,
  "execution_mode":"scan_then_align"
}
```

需要当前operator、相机新鲜画面与现场准备完成，再向任务control发送 `{"request_id":"example-start-001","action":"start"}`。多个目标使用quantity=all和target_count=N（1～64）；所有目标使用quantity=all并省略或清空target_count。文字中“一个”与数量选项冲突时拒绝，不猜用户意图。

停止可选携带 `expected_generation`，例如 `{"request_id":"example-stop-001","action":"stop","expected_generation":2}`。设备在事务中比较任务轮次，不匹配即拒绝；stop不接受 `expected_revision`。不带条件的stop保持兼容，其他动作的字段约束不变。公共relay复用 `pi.visibot.ControlInput`，两端须同版本；现有网页/小程序仍可使用原停止格式，语音刷新使用条件停止。

任务响应含task_id、goal、state、generation、round_generation、事件、结果摘要/照片；阶段、扫描/识别进度、最终复核尝试数等在状态中展示。完成数只统计通过验证的目标；目标照、亮灯成功和回正分别报告。网页/小程序必须显示失败原因、准备不足和在途状态。

手动动作包括request_id、expires_at（Unix秒）、steps，例如移动、灯光、拍照；不得用旧位置猜相对移动。控制权/任务租约约30秒，前台通常每10秒续约；按同一task_id/generation续约，不能因WS重连就自动start。

## 微信

小程序默认“记住连接”先请求 `GET /api/vision/devices?student_id=用户编号`，携带原用户连接凭证；返回列表必须包含所选设备才本机保存。此流程不调用微信code接口，后续仍使用相同公共设备鉴权。401/403要求重新输入，普通网络错误保留记忆；清除仅删除本机连接，不撤销其他客户端授权。下面的微信会话接口供已有会话兼容及可选微信功能。

`POST /api/mp/session` 接受真实wx.login code，可携带device_id与parent_credential首次绑定；否则返回绑定所需ticket，后续带一次性binding_code完成。`POST P/binding-codes` 由原始用户凭证签发10分钟一次性码；微信会话不能继续签发。

`DELETE /api/mp/session` 撤销当前绑定；`GET /api/mp/config` 提供微信/订阅配置状态，`POST /api/mp/subscription` 记录用户接受的任务通知。会话授权绑定到用户和设备，密码轮换/撤销授权后不得继续访问。真实code交换只发生在服务器，不在客户端放AppSecret。

## 实时协议与失败

WebSocket先发hello（token、student_id、device_id、client_id，观看用control=false）。二进制JPEG帧带协议头/序号，客户端完成消费后发preview_ack；不能重复请求堆积帧。状态与历史摘要独立于视频。已有网页/小程序实现可作为协议调用范例。

400/422表示格式或准备条件不满足，401/403表示鉴权/授权失败，409表示任务/控制冲突，429或503表示忙或服务不可用，502表示上游失败。公共错误带简短detail、error_code、request_id；不要把原始供应商正文/凭证塞入用户错误信息。请求失败不等于没有目标，响应不确定不允许重放物理动作。


## 开机自动准备

已核实的 PT 云台可启用 `VISION_STARTUP_CHECK=pan_tilt_feedback`，重启后自动读取实际角度并校验已保存范围，通过后直接对话。首次安装仍须设置范围；不自动运动或恢复旧任务。配置、`startup_check` 字段及部署步骤见[开机自检](VISIBOT_STARTUP.md)。


### 语音上传恢复（2026-12-02）

ASR 上传由专属 Nginx 路径完整接收后再送入应用，Pi 转写/解析/动态播报复用连接；仅连接失败或明确上传 408 共用最多两次尝试，不重试不确定上传或物理动作。配置、故障区分及验收见[语音上传与连接恢复](VISIBOT_ASR_UPLOAD.md)。
