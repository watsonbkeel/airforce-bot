"""Run the public relay or private perception gateway."""
import argparse
import logging
import os
from pathlib import Path
import shlex


def load_env(path):
    for line in Path(path).read_text().splitlines():
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        key, value = line.split('=', 1)
        value = value.strip()
        os.environ[key.strip()] = shlex.split(value)[0] if value[:1] in ('"', "'") else value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('service', choices=['public', 'cloud'])
    parser.add_argument('--env', type=Path)
    args = parser.parse_args()
    if args.env:
        load_env(args.env)
    logging.basicConfig(level=logging.INFO)
    import uvicorn
    if args.service == 'public':
        from .app import create_app
        host, port = os.environ.get('PUBLIC_HOST', '127.0.0.1'), int(os.environ.get('PUBLIC_PORT', '9100'))
    else:
        from .vision_cloud import create_app
        host, port = os.environ.get('VISIBOT_CLOUD_HOST', '127.0.0.1'), int(os.environ.get('VISIBOT_CLOUD_PORT', '19101'))
    uvicorn.run(create_app(), host=host, port=port, access_log=False)


if __name__ == '__main__':
    main()
