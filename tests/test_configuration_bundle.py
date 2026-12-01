import importlib.util
import json
from pathlib import Path
import stat

import pytest

spec = importlib.util.spec_from_file_location('init_config', Path(__file__).parents[1] / 'scripts/init_config.py')
config = importlib.util.module_from_spec(spec)
spec.loader.exec_module(config)


def test_generated_credentials_match_across_hosts_and_never_include_provider_keys_on_pi(tmp_path):
    out = config.generate(tmp_path / 'private', 'https://bot.example.com', 'http://100.64.0.10:8765', '100.64.0.20')
    env = lambda name: dict(line.split('=', 1) for line in (out / name).read_text().splitlines())
    server, cloud, pi = (env(name) for name in ['server.env', 'cloud.env', 'pi.env'])
    assert server['VISION_RELAY_CAMERA_TOKEN'] == pi['VISION_WEB_TOKEN'] == pi['VISIBOT_SPEECH_TOKEN']
    assert cloud['VISIBOT_CLOUD_GATEWAY_TOKEN'] == pi['VISION_CLOUD_GATEWAY_TOKEN']
    assert not any(k.endswith('API_KEY') for k in pi)
    assert pi['VISION_OWNER_URL'] == 'http://100.64.0.10:8765'
    assert len(json.loads((out / 'connection.json').read_text())['password']) >= 32
    assert all(stat.S_IMODE(p.stat().st_mode) == 0o600 for p in out.iterdir())
    with pytest.raises(FileExistsError):
        config.generate(out, 'https://bot.example.com', 'http://100.64.0.10:8765', '100.64.0.20')


def test_generated_owner_url_matches_the_actual_voice_client(tmp_path, monkeypatch):
    from pi.vision_client import VisionClient
    out = config.generate(tmp_path / 'private', 'https://bot.example.com', 'http://100.64.0.10:8765', '100.64.0.20')
    for line in (out / 'pi.env').read_text().splitlines():
        key, value = line.split('=', 1)
        monkeypatch.setenv(key, value)
    client = VisionClient()
    assert client.url == 'http://100.64.0.10:8765'


@pytest.mark.parametrize('url', ['http://100.1.2.3:8765', 'http://100.999.1.1:8765',
    'http://100.64.0.10', 'http://100.64.0.10:0', 'http://100.64.0.10:65536',
    'https://100.64.0.10:8765', 'http://[fd00::1]:8765'])
def test_reject_unsupported_or_public_pi_addresses_before_writing(tmp_path, url):
    with pytest.raises(ValueError):
        config.generate(tmp_path / 'private', 'https://bot.example.com', url, '100.64.0.20')
    assert not (tmp_path / 'private').exists()


def test_ipv6_gateway_is_rejected_before_writing(tmp_path):
    with pytest.raises(ValueError):
        config.generate(tmp_path / 'private', 'https://bot.example.com', 'http://100.64.0.10:8765', 'fd00::1')
    assert not (tmp_path / 'private').exists()


@pytest.mark.parametrize('url', ['http://192.168.1.10:8765', 'http://10.0.0.10:8765', 'http://172.16.0.10:8765'])
def test_generator_rejects_http_lan_addresses_disallowed_by_public_relay(tmp_path, url):
    with pytest.raises(ValueError):
        config.generate(tmp_path / 'private', 'https://bot.example.com', url, '100.64.0.20')
    assert not (tmp_path / 'private').exists()


def test_generated_device_grant_loads_in_the_real_public_relay(tmp_path, monkeypatch):
    from server.vision_relay import load_devices
    out = config.generate(tmp_path / 'private', 'https://bot.example.com', 'http://100.64.0.10:8765', '100.64.0.20')
    for line in (out / 'server.env').read_text().splitlines():
        key, value = line.split('=', 1)
        monkeypatch.setenv(key, value)
    monkeypatch.setenv('VISION_DEVICES_FILE', str(out / 'devices.json'))
    assert load_devices()['camera']['base_url'] == 'http://100.64.0.10:8765'
