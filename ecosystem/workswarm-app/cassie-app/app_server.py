# -*- coding: utf-8 -*-
"""CASSIE 决策台应用服务端（stdlib，无第三方依赖）。

职责：
- 静态托管入口页与 assets/
- 把 /api/* 与 /cassie/*（含 /assets/*）同源代理到 CASSIE 后端（默认 127.0.0.1:8000），
  保证 iframe 内前端以同源相对路径调用 /api，不产生跨域。
- 提供市场生命周接口 GET /_workswarm/status 与 POST /_workswarm/shutdown（Bearer 状态令牌）。
环境变量：WORKSWARM_APP_HOST/PORT、CASSIE_BACKEND、WORKSWARM_STATUS_TOKEN、WORKSWARM_INSTANCE_CONTEXT。
"""
from __future__ import annotations

import http.client
import json
import os
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

_HERE = Path(__file__).resolve().parent
ROOT = _HERE if (_HERE / "index.html").is_file() else _HERE.parent
BACKEND = os.environ.get("CASSIE_BACKEND", "http://127.0.0.1:8000").rstrip("/")
HOST = os.environ.get("WORKSWARM_APP_HOST", "127.0.0.1")
PORT = int(os.environ.get("WORKSWARM_APP_PORT", "18765"))
TOKEN = os.environ.get("WORKSWARM_STATUS_TOKEN", "")


def _instance() -> tuple[str, str]:
    ref = os.environ.get("WORKSWARM_INSTANCE_CONTEXT", "")
    try:
        data = json.loads(Path(ref).read_text(encoding="utf-8"))
        return str(data.get("app_id", "cassie-app")), str(data.get("instance_id", "local-1"))
    except Exception:  # noqa: BLE001
        return "cassie-app", "local-1"


def _host_ok(host_header: str) -> bool:
    host = (host_header or "").split(":")[0].lower()
    return host in ("127.0.0.1", "localhost", "[::1]") or host.endswith(".localhost")


class Handler(BaseHTTPRequestHandler):
    server_version = "CASSIEApp/1.0"

    def _auth_ok(self) -> bool:
        auth = self.headers.get("Authorization", "")
        return bool(TOKEN) and auth == f"Bearer {TOKEN}"

    def _no_store(self) -> None:
        self.send_header("Cache-Control", "no-store")

    def _send_bytes(self, code: int, body: bytes, ctype: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self._no_store()
        self.end_headers()
        self.wfile.write(body)

    def _status(self) -> None:
        if not self._auth_ok():
            return self._send_bytes(401, b'{"error":"unauthorized"}', "application/json")
        app_id, inst = _instance()
        body = json.dumps({"app_id": app_id, "instance_id": inst, "seq": 1, "state": "running"}).encode()
        self._send_bytes(200, body, "application/json")

    def _shutdown(self) -> None:
        if not self._auth_ok():
            return self._send_bytes(401, b'{"error":"unauthorized"}', "application/json")
        self._send_bytes(200, b'{"ok":true}', "application/json")
        threading.Timer(0.2, lambda: os._exit(0)).start()

    def _proxy(self, upstream_path: str) -> None:
        u = urllib.parse.urlsplit(BACKEND)
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else None
        headers = {}
        for k in ("Content-Type", "Accept", "Authorization"):
            if self.headers.get(k):
                headers[k] = self.headers[k]
        conn = http.client.HTTPConnection(u.hostname, u.port or 80, timeout=600)
        try:
            conn.request(self.command, upstream_path, body=body, headers=headers)
            resp = conn.getresponse()
            self.send_response(resp.status)
            for k, v in resp.getheaders():
                if k.lower() in ("transfer-encoding", "connection", "content-length", "content-encoding"):
                    continue
                self.send_header(k, v)
            self._no_store()
            self.end_headers()
            while True:
                chunk = resp.read(4096)
                if not chunk:
                    break
                self.wfile.write(chunk)
                self.wfile.flush()
        except Exception:  # noqa: BLE001
            try:
                self._send_bytes(502, b'{"error":"backend unreachable"}', "application/json")
            except Exception:  # noqa: BLE001
                pass
        finally:
            conn.close()

    def _route(self) -> None:
        if not _host_ok(self.headers.get("Host", "")):
            return self._send_bytes(403, b'{"error":"bad host"}', "application/json")
        path = urllib.parse.urlsplit(self.path).path
        q = urllib.parse.urlsplit(self.path).query
        if path in ("/", "/index.html"):
            return self._send_bytes(200, (ROOT / "index.html").read_bytes(), "text/html; charset=utf-8")
        if path.startswith("/assets/"):
            f = (ROOT / path.lstrip("/")).resolve()
            if f.is_file() and str(f).startswith(str(ROOT)):
                ctype = "image/png" if f.suffix == ".png" else "application/octet-stream"
                return self._send_bytes(200, f.read_bytes(), ctype)
            return self._proxy(self.path)  # iframe 页的 /assets/* 交给 CASSIE 后端
        if path == "/_workswarm/status":
            return self._status()
        if path == "/_workswarm/shutdown":
            return self._shutdown()
        # iframe 入口：/cassie/<...> -> 后端 /<...>
        if path == "/cassie" or path.startswith("/cassie/"):
            rest = path[len("/cassie"):] or "/"
            return self._proxy(rest + (("?" + q) if q else ""))
        if path.startswith("/api/"):
            return self._proxy(self.path)
        return self._send_bytes(404, b"not found", "text/plain")

    do_GET = _route

    def do_POST(self) -> None:  # noqa: N802
        path = urllib.parse.urlsplit(self.path).path
        if path in ("/_workswarm/shutdown", "/_workswarm/status"):
            return self._route()
        self._route()

    def log_message(self, fmt, *args):  # noqa: A003
        print("[cassie-app]", self.address_string(), fmt % args, flush=True)


def main() -> None:
    srv = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"[cassie-app] listening http://{HOST}:{PORT} -> backend {BACKEND}", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
