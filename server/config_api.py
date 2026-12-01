#!/usr/bin/env python3
"""极简配置接口：给 web/radar.html 读写 radar_config.json。

只依赖标准库，默认监听 127.0.0.1:8788。
鉴权交给前置 Nginx（Basic Auth）；如需额外令牌，设置环境变量 RADAR_API_TOKEN。
"""
import json
import os
import tempfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

LISTEN_HOST = os.environ.get('RADAR_LISTEN_HOST', '127.0.0.1')
LISTEN_PORT = int(os.environ.get('RADAR_LISTEN_PORT', '8788'))
CONFIG_PATH = os.environ.get('RADAR_CONFIG', '/etc/github-radar/radar_config.json')
API_TOKEN = os.environ.get('RADAR_API_TOKEN', '')
ALLOWED = {'ai', 'roleplay', 'creative', 'selfhosted', 'security'}


def load_config():
    try:
        with open(CONFIG_PATH, encoding='utf-8') as f:
            data = json.load(f)
    except Exception:
        data = {}
    return {'categories': [c for c in data.get('categories', []) if c in ALLOWED],
            'keywords': data.get('keywords', []),
            'updated_at': data.get('updated_at', '')}


def save_config(data):
    cats = [c for c in data.get('categories', []) if c in ALLOWED]
    kws = []
    for k in data.get('keywords', [])[:10]:
        k = str(k).strip()[:40]
        if k and k not in kws:
            kws.append(k)
    cfg = {'categories': cats, 'keywords': kws,
           'updated_at': __import__('datetime').datetime.now().isoformat(timespec='seconds')}
    os.makedirs(os.path.dirname(CONFIG_PATH), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(CONFIG_PATH), prefix='.radar-', suffix='.tmp')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump(cfg, f, ensure_ascii=False, indent=1)
        os.replace(tmp, CONFIG_PATH)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    return cfg


class Handler(BaseHTTPRequestHandler):
    server_version = 'github-radar-config'

    def log_message(self, *args):
        pass

    def _json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _allowed(self):
        if not API_TOKEN:
            return True
        return self.headers.get('Authorization', '') == 'Bearer ' + API_TOKEN

    def do_GET(self):
        if not self.path.startswith('/api/radar-config'):
            return self._json({'error': 'not found'}, 404)
        if not self._allowed():
            return self._json({'error': 'unauthorized'}, 401)
        return self._json(load_config())

    def do_POST(self):
        if not self.path.startswith('/api/radar-config'):
            return self._json({'error': 'not found'}, 404)
        if not self._allowed():
            return self._json({'error': 'unauthorized'}, 401)
        n = int(self.headers.get('Content-Length') or 0)
        if n > 8192:
            return self._json({'error': 'too large'}, 413)
        try:
            data = json.loads(self.rfile.read(n).decode('utf-8', 'replace') or '{}')
        except Exception:
            return self._json({'error': 'bad json'}, 400)
        return self._json({'ok': True, 'config': save_config(data)})


def main():
    ThreadingHTTPServer((LISTEN_HOST, LISTEN_PORT), Handler).serve_forever()


if __name__ == '__main__':
    main()
