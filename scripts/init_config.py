#!/usr/bin/env python3
"""Create a private configuration bundle without starting services or hardware."""
import argparse
import ipaddress
import json
import os
from pathlib import Path
import re
import secrets
from urllib.parse import urlsplit


def private_ipv4(value):
    address = ipaddress.IPv4Address(value)
    if not any(address in ipaddress.ip_network(cidr) for cidr in
               ('10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16', '100.64.0.0/10')):
        raise ValueError('必须使用RFC1918私网或Tailscale IPv4地址')
    return address


def root_url(value, *, public=False):
    p = urlsplit(value)
    if (p.scheme not in (('https',) if public else ('http', 'https')) or not p.hostname
            or p.username or p.password or p.path not in ('', '/') or p.query or p.fragment
            or any(c.isspace() for c in value)):
        raise ValueError('地址必须是完整服务根地址，不含密码、路径或参数')
    if p.port is not None and not 1 <= p.port <= 65535:
        raise ValueError('端口无效')
    if not public:
        address = private_ipv4(p.hostname)
        if address not in ipaddress.ip_network('100.64.0.0/10'):
            raise ValueError('公共中继的HTTP设备地址仅支持Tailscale；请使用设备的100.64.0.0/10地址')
        if p.scheme != 'http' or p.port is None:
            raise ValueError('生成器要求私网HTTP设备地址及显式端口，例如http://100.64.0.10:8765')
    return value.rstrip('/')


def generate(output, public_url, pi_url, server_ip, user_id='operator1', device_id='camera'):
    public_url = root_url(public_url, public=True)
    pi_url = root_url(pi_url)
    private_ipv4(server_ip)
    if not re.fullmatch(r'[A-Za-z0-9_-]{2,32}', user_id) or not re.fullmatch(r'[A-Za-z0-9_-]{1,64}', device_id):
        raise ValueError('用户或设备编号无效')
    output = Path(output)
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    device_token, gateway_token, password = (secrets.token_urlsafe(32) for _ in range(3))
    values = {
        'server.env': {
            'PUBLIC_HOST': '127.0.0.1', 'PUBLIC_PORT': '9100',
            'STATE_DIRECTORY': '/var/lib/airforce-bot-server',
            'AIRFORCE_CREDENTIAL_DB': '/var/lib/airforce-bot-server/credentials.sqlite3',
            'VISION_DEVICES_FILE': '/etc/airforce-bot/devices.json',
            'VISION_RELAY_CAMERA_TOKEN': device_token,
            'VISIBOT_MP_STATE_DIR': '/var/lib/airforce-bot-server/mp',
            'VISIBOT_ASR_BASE_URL': 'https://api.deepseek.com/v1', 'VISIBOT_ASR_API_KEY': '',
            'VISIBOT_TTS_BACKEND': 'deepseek', 'VISIBOT_TTS_BASE_URL': 'https://api.deepseek.com/v1',
            'VISIBOT_TTS_API_KEY': '', 'VISIBOT_TTS_VOICE_ID': 'tide', 'VISIBOT_TTS_SPEED': '1.25',
            'VISIBOT_INTENT_BASE_URL': 'https://api.deepseek.com/v1',
            'VISIBOT_INTENT_API_KEY': '', 'VISIBOT_INTENT_MODEL': '',
            'VISIBOT_WECHAT_APP_ID': '', 'VISIBOT_WECHAT_APP_SECRET': '',
        },
        'cloud.env': {
            'VISIBOT_CLOUD_HOST': server_ip, 'VISIBOT_CLOUD_PORT': '19101',
            'VISIBOT_CLOUD_ENABLED': '1', 'VISIBOT_CLOUD_GATEWAY_TOKEN': gateway_token,
            'VISIBOT_CLOUD_BASE_URL': '', 'VISIBOT_CLOUD_MODEL': '', 'VISIBOT_CLOUD_API_KEY': '',
            'VISIBOT_CLOUD_FALLBACK_BASE_URL': '', 'VISIBOT_CLOUD_FALLBACK_MODEL': '',
            'VISIBOT_CLOUD_FALLBACK_API_KEY': '', 'VISIBOT_CLOUD_TIMEOUT': '12',
        },
        'pi.env': {
            'STATE_DIRECTORY': '/var/lib/airforce-bot-pi',
            'VISION_WEB_HOST': urlsplit(pi_url).hostname,
            'VISION_WEB_PORT': str(urlsplit(pi_url).port or 8765),
            'VISION_WEB_TOKEN': device_token, 'VISION_DEVICE_ID': device_id,
            'VISION_UNIFIED_CONTROL': '1', 'VISION_OWNER_URL': pi_url,
            'VISION_TASK_DB': '/var/lib/airforce-bot-pi/visibot.sqlite3',
            'VISION_IMAGE_DIR': '/var/lib/airforce-bot-pi/images',
            'VISION_BASE_DIR': '/opt/airforce-bot/hardware/ugv_rpi',
            'VISION_PYTHON': '/usr/bin/python3', 'VISION_SERIAL': '/dev/serial0',
            'VISION_CLOUD_GATEWAY_URL': 'http://' + server_ip + ':19101',
            'VISION_CLOUD_GATEWAY_TOKEN': gateway_token,
            'VISIBOT_SPEECH_URL': public_url + '/api/vision/devices/' + device_id,
            'VISIBOT_SPEECH_TOKEN': device_token,
            'VISIBOT_PROMPT_CACHE': '/var/lib/airforce-bot-pi/prompts',
            'VOSK_ZH_PATH': '/opt/airforce-bot/models/vosk-model-small-cn-0.22',
            'CAPTURE_DEVICE': 'plughw:CARD=MCP01,DEV=0',
            'PLAYBACK_DEVICE': 'plughw:CARD=MCP01,DEV=0',
            'MIC_GAIN': '1.0', 'VAD_THRESHOLD': '450',
        },
    }
    for name, rows in values.items():
        (output / name).write_text(''.join(k + '=' + v + '\n' for k, v in rows.items()))
    (output / 'devices.json').write_text(json.dumps({device_id: {
        'base_url': pi_url, 'token_env': 'VISION_RELAY_CAMERA_TOKEN', 'students': [user_id]}}, indent=2) + '\n')
    (output / 'connection.json').write_text(json.dumps({
        'user_id': user_id, 'device_id': device_id, 'password': password, 'public_url': public_url}, indent=2) + '\n')
    for path in output.iterdir():
        path.chmod(0o600)
    return output


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', required=True)
    p.add_argument('--public-url', required=True)
    p.add_argument('--pi-url', required=True)
    p.add_argument('--server-ip', required=True)
    p.add_argument('--user-id', default='operator1')
    p.add_argument('--device-id', default='camera')
    args = p.parse_args()
    os.umask(0o077)
    output = generate(args.output, args.public_url, args.pi_url, args.server_ip, args.user_id, args.device_id)
    print('已生成私有配置目录：' + str(output))
    print('填写服务器模型配置后按部署文档分发；不要提交此目录。连接密码保存在connection.json。')


if __name__ == '__main__':
    main()
