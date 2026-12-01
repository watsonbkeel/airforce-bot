# 固定提示音

`tide-wake-20261201-v6/` 包含76段已经核对话术的AI合成WAV及逐文件SHA-256、格式、时长、来源manifest。它们是固定交互话术，不含用户录音。来源标识为 `deepseek:tide`；使用音频仍应遵守对应服务条款。

唤醒音“到，请指示！”由两个片段拼接：“到”有效1.8倍速、3倍线性增益；“请指示”有效1.5倍速、1.2倍增益；中间停顿140ms，保留音高。“到”保留现场要求的少量削波。manifest的speed=1.25是生成源语速，具体后处理见wake条目的postprocessing。

```bash
.venv/bin/python scripts/visibot_prompt_pack.py verify --bundle assets/prompts/tide-wake-20261201-v6
sudo -u airforce-pi .venv/bin/python scripts/visibot_prompt_pack.py install \
  --bundle assets/prompts/tide-wake-20261201-v6 --cache /var/lib/airforce-bot-pi/prompts
```

固定反馈从本地缓存播放，清单外动态短句请求服务器TTS。更换提示音使用新的version；先校验精确话术，再通过install原子切换。不要只替换一个WAV而不更新manifest摘要。build命令可从本人录音或已配置的真实TTS服务生成；不会默认调用付费服务。
