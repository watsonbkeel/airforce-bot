# 第三方依赖与许可

本项目源码沿用来源工程MIT许可证，完整版权与许可声明保留在根目录LICENSE；保留该声明不表示需要运行来源工程的其他服务。新增独立入口和部署代码按同一许可证分发。

- Python依赖：FastAPI、Pydantic、Uvicorn、HTTPX、cryptography、websockets、Pillow、pypinyin；Pi另用Vosk、pySerial和系统Picamera2/OpenCV/NumPy/PyYAML。各项目保留自身许可证，依赖清单见requirements文件。
- [Waveshare UGV Raspberry Pi](https://github.com/waveshareteam/ugv_rpi)：外部硬件依赖，仓库标识GPL-3.0。本项目不复制其源码；按Pi文档另行获取并保留其许可。分发包含该库的集成镜像/程序时，需评估并履行相应GPL义务，不能把整个集成产物仅标为MIT。
- [Vosk模型](https://alphacephei.com/vosk/models)：中文模型另行下载，具体模型许可看官方对应条目；权重不打包。
- 固定提示音是AI合成的交互短句，来源与后处理见[提示音说明](../assets/prompts/README.md)及manifest。音频/在线模型使用另受对应服务条款约束，源码MIT声明不替代服务授权。
- 微信登录/订阅需用户自己的小程序资质、AppID、服务器域名与Secret。

仓库不包含任何真实供应商密钥、微信Secret、用户连接密码、运行数据库、参考照片、现场录音或厂商安装镜像。
