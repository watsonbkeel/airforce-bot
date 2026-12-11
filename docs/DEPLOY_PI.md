> MCP01双重音量修正：按USB单元识别PCM,1总音量，写入时将同单元PCM,0声道归一化。见[音量说明](VISIBOT_VOLUME.md)。

# 树莓派安装

> 2026-12-02：新增网页与小程序音箱音量控制，支持实际回读和 0–100% 调节，接口与部署见[音量控制](VISIBOT_VOLUME.md)。

建议Raspberry Pi OS 64位Bookworm或更新版本，Python 3.11+，支持Picamera2的CSI摄像头，以及兼容Waveshare云台协议的双轴云台。当前音频配置以Lenovo MCP01 / thinkplus便携智能会议音箱为例，USB设备须开机并处于USB模式；其他设备按ALSA名称更改。

## 1. 系统依赖与源码

```bash
sudo apt update
sudo apt install -y git python3-venv python3-picamera2 python3-opencv python3-numpy \
  python3-pil python3-serial python3-yaml python3-cryptography alsa-utils ffmpeg unzip
sudo git clone https://github.com/watsonbkeel/airforce-bot.git /opt/airforce-bot
cd /opt/airforce-bot
sudo python3 -m venv --system-site-packages .venv
sudo .venv/bin/python -m pip install -r requirements-pi.txt
sudo useradd --system --home-dir /var/lib/airforce-bot-pi --shell /usr/sbin/nologin airforce-pi
sudo usermod -aG audio,dialout,video,render airforce-pi
sudo install -d -o airforce-pi -g airforce-pi -m 0700 /var/lib/airforce-bot-pi
sudo install -d -o root -g airforce-pi -m 0750 /etc/airforce-bot
```

`VISION_PYTHON=/usr/bin/python3` 专门运行相机和硬件子进程，使用apt安装的Picamera2/OpenCV/NumPy。主API与Vosk语音运行在 `.venv` 中。Pi也需要完整的 `server/` 目录中的配置/音频公共辅助代码，但不启动服务器进程，也不接收供应商API密钥。仅测试环境安装 `requirements-dev.txt`；不要在真机venv额外安装headless OpenCV覆盖相机环境。

## 2. 外部硬件库、UART和本地唤醒模型

本仓库不打包厂商工程。参考适配的外部库快照：

```bash
sudo mkdir -p hardware models
sudo git clone https://github.com/waveshareteam/ugv_rpi.git hardware/ugv_rpi
sudo git -C hardware/ugv_rpi checkout 3ae9f203f61bfaaf123ee376f78247d007880b0c
```

实际依赖厂商 `base_ctrl.py`、同目录 `config.yaml`、pySerial/PyYAML/NumPy及 `BaseController.gimbal_ctrl`/`gimbal_dev_close`。保留厂商许可证。不要运行它的整机setup/install脚本，它们可能修改启动项或接管硬件。该快照已核对接口，尚未在全新硬件组合实测。

通过 `sudo raspi-config` 关闭串口登录shell、启用硬件UART，按该板型接线与波特率115200配置 `/dev/serial0`；需要时由现场人员重启。不要盲目覆写boot配置。UART配置可能占用板载蓝牙，应先确认，再决定是否用USB蓝牙适配器。系统中不能有另一个进程同时控制这组串口/相机/麦克风；先由管理员判断现有用途，不要自动停止未知服务。

本地中文唤醒使用Vosk小模型，从[官方模型列表](https://alphacephei.com/vosk/models)下载 `vosk-model-small-cn-0.22`，核对来源与模型许可，解压后应有：

```
/opt/airforce-bot/models/vosk-model-small-cn-0.22/am/
/opt/airforce-bot/models/vosk-model-small-cn-0.22/conf/
```

不要多嵌套一层同名目录。模型权重不包含在Git仓库里。

## 3. 配置音频和提示音

使用[服务器步骤](DEPLOY_SERVER.md)同一次生成的 `pi.env`，通过SSH传来后安装：

```bash
sudo install -o airforce-pi -g airforce-pi -m 0600 /安全传入目录/pi.env /etc/airforce-bot/pi.env
arecord -l
aplay -l
sudoedit /etc/airforce-bot/pi.env
```

确认 `CAPTURE_DEVICE`、`PLAYBACK_DEVICE` 对应真实设备，如 `plughw:CARD=MCP01,DEV=0`。使用稳定CARD名，USB插口号不等于ALSA卡号。MCP01中间绿灯且USB模式时才可正常收放音；USB上电不代表音箱已打开。

```bash
sudo -u airforce-pi .venv/bin/python scripts/visibot_prompt_pack.py install \
  --bundle assets/prompts/tide-wake-20261201-v6 --cache /var/lib/airforce-bot-pi/prompts
sudo -u airforce-pi /usr/bin/python3 -c 'import picamera2, cv2, numpy, PIL, serial, yaml; print("硬件依赖导入通过")'
```

导入验证不打开相机、不移动云台。音量先看 `amixer -c MCP01 scontrols`，再选实际的扬声器控件调整；不要假设所有声卡都叫Speaker或PCM。固定提示音可在现场明确试音时播放；启动检查脚本仅列举设备，不录音、不播放。

## 4. 选择灯光协议并建立中位

**必须根据真实板型、固件与接线选择灯光协议后再试灯。** 模板故意使用无效占位值，避免误发控制指令：

```bash
sudo install -o airforce-pi -g airforce-pi -m 0600 deploy/pi/light-profile.json.example /var/lib/airforce-bot-pi/vision-light-profile.json
sudoedit /var/lib/airforce-bot-pi/vision-light-profile.json
```

| protocol | 含义 |
|---|---|
| `ugv` | UGV头灯T132/IO5，辅助IO4保持0 |
| `pan_tilt` | 旧PT固件T41/SA，SB保持0 |
| `pan_tilt_v09` | 官方PT v0.9的T132映射 |
| `pan_tilt_a1a2_positive` | 特定独立云台把A1/A2接到灯的正向输出，含看门狗续发；**禁止用于有轮底盘** |

没有profile时的历史默认是ugv，因此新安装务必显式创建文件；不能轮流试发所有协议来猜板型。

新设备还没有 `vision-home.json`。由现场人员通过厂商调试流程确认安全的绝对X/Y命令坐标，记录所需中位；不把当前软件默认0当作实测位置。在 `/var/lib/airforce-bot-pi/vision-home.json` 写入 `{"x":实际整数X,"y":实际整数Y}`，文件属主airforce-pi、权限0600。X取-180～180、Y取-30～90，并须在该设备实际机械范围内。配置文件保存本身不会运动。不要从其他设备复制角度。

## 5. 安装两个Pi服务

确认所选设备空闲后执行；启动语音服务会打开配置的麦克风，启动视觉服务不会自动移动或开启相机。

```bash
sudo install -m 0644 deploy/pi/airforce-vision.service deploy/pi/airforce-voice.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now airforce-vision.service airforce-voice.service
sudo systemctl status airforce-vision airforce-voice --no-pager
sudo journalctl -u airforce-vision -u airforce-voice -n 80 --no-pager
```

监听地址是 `pi.env` 中的Pi私网IP，必须已在本机就绪。只允许服务器/可信管理设备访问8765。语音服务等待USB设备时处于activating是正常现象；插好并开机后会继续启动。

## 6. 现场准备和验收

从可信私网打开 `http://Pi私网IP:8765/`。本地维护页面用 `VISION_WEB_TOKEN` 连接；它不是日常用户密码，不分发给普通用户。

1. 现场确认区域安全，显式“回中”。它会真实运动到前一步已确认的中位，建立当前位置；没有中位文件时会拒绝。
2. 根据实际镜头/方向，确认计划水平和垂直安全范围。有限范围模式不需要编造视场角；实测完整标定才填fov等参数。启用位置反馈自检后重启自动校验；未启用时按界面现场恢复既有配置。
3. 需要改默认朝向时，通过页面小角度手动移动，确认位置后在本地维护页“将当前位置设为默认中位”。公共页面不能修改默认中位。
4. 打开相机预览，检查方向、画面新鲜度、语音收放音和真实模型响应。
5. 说“防空营长”→“找到一个充电宝并瞄准”，核对结果照、2秒亮灯关闭和回正；再验多目标、停止与换任务。
6. 失败后按提示说“刷新任务”及完整近音，确认旧轮次停止、关灯、真实位置复查、安全回中及“请说新任务”；新目标必须重说。刷新要求启用并核验PT位置反馈，不绕过真实故障。
7. 唤醒后20秒不说下一步指令，确认仅收尾本语音端任务，安全回中、关闭空闲相机并等待新唤醒；识别/解析正在处理时不应误判沉默。另验远近唤醒、同句目标、否定/句中提及及回声不会误启动。

正常任务的返回中位、停止后的保护及服务重启的位置未知是不同状态。不能为了演示而跳过确认或把失败标为完成。

## 蓝牙与升级

USB是本指南默认可配置路径。代码带蓝牙状态/路由入口，但systemd系统用户默认没有PipeWire/Pulse会话；若要蓝牙，需要为同一服务账户配置用户音频会话、DBus/BlueZ权限、运行目录及服务命名空间访问，再分别验输入输出，不能只凭“配对成功”判断能对话。USB无需这个流程。

升级前等待任务结束或由用户显式停止；备份Pi配置、任务数据库、照片加密密钥、照片、中位、安全范围和灯光profile。安装新代码只重启所需本项目服务，启用位置反馈自检后重启自动校验位置。不得自动运动、播放或取像来代替现场验收。

本次更新的七个Pi文件为 `visibot.py`、`visibot_prompts.py`、`visibot_capture.py`、`visibot_voice.py`、`vision_client.py`、`vision_runtime.py`、`vision_api.py`。唤醒词图复用原Vosk模型，76条固定提示音不变，刷新短句走现有动态TTS。同步服务器共享schema后，按变更重启 `airforce-vision`、`airforce-voice`，保留私有配置。旧环境若沿用不同目录/服务名，须先比对真实入口并制作限定补丁，不能直接以独立模板覆盖。行为见[口令核对](VISIBOT_KEYWORD_WAKE.md)、[刷新和空闲收尾](VISIBOT_REFRESH.md)、[结果照复核](VISIBOT_FINAL_RECHECK.md)。


## 开机自动准备

已核实的 PT 云台可启用 `VISION_STARTUP_CHECK=pan_tilt_feedback`，重启后自动读取实际角度并校验已保存范围，通过后直接对话。首次安装仍须设置范围；不自动运动或恢复旧任务。配置、`startup_check` 字段及部署步骤见[开机自检](VISIBOT_STARTUP.md)。


### 语音上传恢复（2026-12-02）

ASR 上传由专属 Nginx 路径完整接收后再送入应用，Pi 转写/解析/动态播报复用连接；仅连接失败或明确上传 408 共用最多两次尝试，不重试不确定上传或物理动作。配置、故障区分及验收见[语音上传与连接恢复](VISIBOT_ASR_UPLOAD.md)。


本地唤醒改为持续收音与分段解码，并限制积压、保护在途指令免受单字杂音取消。实现与验收边界见[唤醒延迟修复](VISIBOT_WAKE_LATENCY.md)。
