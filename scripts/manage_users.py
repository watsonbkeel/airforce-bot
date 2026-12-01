#!/usr/bin/env python3
"""Provision or revoke an operator; never print a connection password."""
import argparse
import getpass
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from server.credentials import Credentials


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--db', required=True)
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument('--from-file', type=Path)
    group.add_argument('--user-id')
    group.add_argument('--revoke')
    args = p.parse_args()
    store = Credentials(args.db)
    if args.revoke:
        store.revoke(args.revoke)
    elif args.from_file:
        value = json.loads(args.from_file.read_text())
        store.add_user(value['user_id'], value['password'])
    else:
        store.add_user(args.user_id, getpass.getpass('新的连接密码（至少16位随机字符）：'))
    print('用户凭证已更新；修改密码会使旧绑定失效。')


if __name__ == '__main__':
    main()
