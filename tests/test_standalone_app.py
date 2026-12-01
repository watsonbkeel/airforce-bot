import json

import httpx
from fastapi.testclient import TestClient

from server.app import create_app
from server.credentials import Credentials


def test_fresh_install_has_only_robot_routes_and_scoped_credentials(tmp_path, monkeypatch):
    store = Credentials(tmp_path / 'credentials.sqlite3')
    store.add_user('operator1', 'test-only-operator-password')
    devices = tmp_path / 'devices.json'
    devices.write_text(json.dumps({'camera': {'base_url': 'http://100.64.0.10:8765',
        'token_env': 'VISION_RELAY_CAMERA_TOKEN', 'students': ['operator1']}}))
    devices.chmod(0o600)
    monkeypatch.setenv('VISION_DEVICES_FILE', str(devices))
    monkeypatch.setenv('VISION_RELAY_CAMERA_TOKEN', 'test-only-device-token')
    monkeypatch.setenv('VISIBOT_MP_STATE_DIR', str(tmp_path / 'mp'))
    seen = []
    def upstream(request):
        seen.append(request)
        return httpx.Response(200, json={'device_id': 'camera'})
    app = create_app(store, vision_transport=httpx.MockTransport(upstream))
    with TestClient(app) as client:
        assert client.get('/health').json()['project'] == '防空营长'
        assert client.get('/vision/').status_code == 200
        for path in ['/api/words', '/api/listening', '/api/scenes', '/api/progress', '/voice/turn', '/internal/tts']:
            assert client.get(path).status_code == 404
        url = '/api/vision/devices/camera/status?student_id=operator1'
        assert client.get(url).status_code == 401
        headers = {'Authorization': 'Bearer test-only-operator-password'}
        assert client.get(url, headers=headers).status_code == 200
        assert client.get(url.replace('operator1', 'another'), headers=headers).status_code == 403
        assert len(seen) == 1
        assert seen[0].headers['Authorization'] == 'Bearer test-only-device-token'


def test_rotating_connection_password_invalidates_old_digest(tmp_path):
    store = Credentials(tmp_path / 'credentials.sqlite3')
    old = 'test-only-old-connection-password'
    store.add_user('operator1', old)
    digest = store.token_hash(old)
    assert store.authenticate_digest(digest) == {'student_id': 'operator1', 'role': 'parent'}
    store.add_user('operator1', 'test-only-new-connection-password')
    assert store.authenticate(old) is None
    assert store.authenticate_digest(digest) is None
    assert old.encode() not in store.path.read_bytes()
