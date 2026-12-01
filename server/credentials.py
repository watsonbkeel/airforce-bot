"""Connection credentials for robot operators; only SHA-256 digests are stored."""
from contextlib import contextmanager
import hashlib
import os
from pathlib import Path
import re
import sqlite3


class Credentials:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        fd = os.open(self.path, os.O_CREAT | os.O_RDWR | getattr(os, 'O_NOFOLLOW', 0), 0o600)
        os.fchmod(fd, 0o600)
        os.close(fd)
        with self.connect() as con:
            con.execute('CREATE TABLE IF NOT EXISTS credentials (hash TEXT PRIMARY KEY, student_id TEXT NOT NULL, role TEXT NOT NULL)')

    @contextmanager
    def connect(self):
        if self.path.is_symlink():
            raise ValueError('凭证数据库不能是符号链接')
        con = sqlite3.connect(self.path, timeout=5)
        try:
            with con:
                yield con
        finally:
            con.close()

    @staticmethod
    def token_hash(token):
        return hashlib.sha256(token.encode()).hexdigest()

    def add_user(self, user_id, password):
        if not isinstance(user_id, str) or not re.fullmatch(r'[A-Za-z0-9_-]{2,32}', user_id):
            raise ValueError('用户编号须为2至32位字母、数字、下划线或连字符')
        if not isinstance(password, str) or len(password) < 16:
            raise ValueError('连接密码须为至少16位随机字符')
        with self.connect() as con:
            con.execute('DELETE FROM credentials WHERE student_id=?', (user_id,))
            con.execute('INSERT INTO credentials VALUES (?,?,?)', (self.token_hash(password), user_id, 'parent'))

    def revoke(self, user_id):
        with self.connect() as con:
            con.execute('DELETE FROM credentials WHERE student_id=?', (user_id,))

    def authenticate(self, token):
        if not isinstance(token, str) or len(token) < 16:
            return None
        return self.authenticate_digest(self.token_hash(token))

    def authenticate_digest(self, digest):
        if not isinstance(digest, str) or not re.fullmatch(r'[a-f0-9]{64}', digest):
            return None
        with self.connect() as con:
            row = con.execute('SELECT student_id,role FROM credentials WHERE hash=?', (digest,)).fetchone()
        return {'student_id': row[0], 'role': row[1]} if row else None
