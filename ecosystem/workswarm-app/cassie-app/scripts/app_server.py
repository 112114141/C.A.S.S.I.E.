# -*- coding: utf-8 -*-
"""CASSIE 决策台应用服务端（仅标准库，无第三方依赖）。

职责：
- 直接托管 CASSIE 前端（`web/` 预构建 dist；无则回退入口页 index.html）
- 把 `/api/*` 同源代理到 CASSIE 后端（默认 `http://127.0.0.1:8000`）
- **启动时自动拉起本机 CASSIE 后端**（若未运行）：自动发现 backend 目录与 venv 解释器，
  以子进程方式启动 `uvicorn app.main:app`；也可用 `CASSIE_BACKEND` 指向已运行/公网后端。
- 提供市场生命周期接口 `GET /_workswarm/status`、`POST /_workswarm/shutdown`。

环境变量：
  WORKSWARM_APP_HOST/PORT、WORKSWARM_STATUS_TOKEN、WORKSWARM_INSTANCE_CONTEXT
  CASSIE_BACKEND（默认 127.0.0.1:8000，可设公网 URL 则不自启）
  CASSIE_AUTOSTART（默认 1；设 0 关闭自动拉起）
  CASSIE_BACKEND_DIR（后端目录，含 app/main.py）
  CASSIE_PYTHON（启动后端的解释器，优先 backend/.venv）
"""
from __future__ import annotations

import http.client
import json
import os
import subprocess
import sys
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

_HERE = Path(__file__).resolve().parent
ROOT = _HERE if ((_HERE / "index.html").is_file() or (_HERE / "web").is_dir()) else _HERE.parent
WEB = ROOT / "web"
HAS_WEB = (WEB / "index.html").is_file()
BACKEND = os.environ.get("CASSIE_BACKEND", "http://127.0.0.1:8000").rstrip("/")
HOST = os.environ.get("WORKSWARM_APP_HOST", "127.0.0.1")
PORT = int(os.environ.get("WORKSWARM_APP_PORT", "18765"))
TOKEN = os.environ.get("WORKSWARM_STATUS_TOKEN", "")
AUTOSTART = os.environ.get("CASSIE_AUTOSTART", "1") not in ("0", "false", "False", "no")

_CTYPES = {
    ".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
    ".mjs": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
    ".json": "application/json; charset=utf-8", ".svg": "image/svg+xml",
    ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".ico": "image/x-icon",
    ".woff": "font/woff", ".woff2": "font/woff2", ".ttf": "font/ttf",
    ".map": "application/json", ".txt": "text/plain; charset=utf-8",
}
_child = None  # type: subprocess.Popen | None


def _ctype(path) -> str:
    return _CTYPES.get(Path(path).suffix.lower(), "application/octet-stream")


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


def _backend_parts():
    u = urllib.parse.urlsplit(BACKEND)
    scheme = u.scheme or "http"
    return u.hostname or "127.0.0.1", (u.port or (443 if scheme == "https" else 80)), scheme


def _health_ok(timeout: float = 1.5) -> bool:
    host, port, scheme = _backend_parts()
    try:
        if scheme == "https":
            import ssl
            conn = http.client.HTTPSConnection(host, port, timeout=timeout,
                                               context=ssl._create_unverified_context())
        else:
            conn = http.client.HTTPConnection(host, port, timeout=timeout)
        conn.request("GET", "/api/health")
        r = conn.getresponse()
        body = r.read(4000)
        conn.close()
        return r.status == 200 and b'"ok"' in body
    except Exception:  # noqa: BLE001
        return False


def _find_backend_dir():
    env = os.environ.get("CASSIE_BACKEND_DIR")
    if env and (Path(env) / "app" / "main.py").is_file():
        return Path(env)
    p = ROOT
    for _ in range(10):
        for cand in (p / "backend", p / "cassie-demo" / "backend"):
            if (cand / "app" / "main.py").is_file():
                return cand
        if p.parent == p:
            break
        p = p.parent
    return None


def _find_python(bdir):
    env = os.environ.get("CASSIE_PYTHON")
    cands = []
    if env:
        cands.append(Path(env))
    if bdir:
        cands += [bdir / ".venv" / "Scripts" / "python.exe", bdir / ".venv" / "bin" / "python"]
    for c in cands:
        if c and c.is_file():
            return str(c)
    return sys.executable


def _try_start_backend() -> bool:
    global _child
    if _health_ok():
        return True
    if not AUTOSTART:
        return False
    host, port, scheme = _backend_parts()
    if host not in ("127.0.0.1", "localhost") or scheme != "http":
        return _health_ok()  # 远端后端，不负责启动
    bdir = _find_backend_dir()
    if not bdir:
        print("[cassie-app] 未找到 backend 目录，跳过自启（可设 CASSIE_BACKEND_DIR）", flush=True)
        return False
    py = _find_python(bdir)
    cmd = [py, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port)]
    try:
        logf = open(ROOT / "backend_autostart.log", "ab", buffering=0)
    except Exception:  # noqa: BLE001
        logf = subprocess.DEVNULL
    print(f"[cassie-app] 自动启动后端: {py} -m uvicorn app.main:app (cwd={bdir}, port={port})", flush=True)
    try:
        _child = subprocess.Popen(cmd, cwd=str(bdir), stdout=logf, stderr=logf, env=dict(os.environ))
    except Exception as e:  # noqa: BLE001
        print("[cassie-app] 启动后端失败:", e, flush=True)
        return False
    for _ in range(80):  # ~40s
        if _health_ok():
            print("[cassie-app] 后端已就绪", flush=True)
            return True
        if _child.poll() is not None:
            break
        time.sleep(0.5)
    print("[cassie-app] 后端启动超时/失败；见 backend_autostart.log，或手动启动后端", flush=True)
    return False


def _ensure_backend_bg() -> None:
    try:
        _try_start_backend()
    except Exception as e:  # noqa: BLE001
        print("[cassie-app] ensure_backend err:", e, flush=True)


class Handler(BaseHTTPRequestHandler):
    server_version = "CASSIEApp/1.1"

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

    def _static(self, base: Path, relpath: str) -> bool:
        try:
            f = (base / relpath).resolve()
        except Exception:  # noqa: BLE001
            return False
        if not str(f).startswith(str(base.resolve())) or not f.is_file():
            return False
        self._send_bytes(200, f.read_bytes(), _ctype(f))
        return True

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

        def _die() -> None:
            global _child
            try:
                if _child and _child.poll() is None:
                    _child.terminate()
            except Exception:  # noqa: BLE001
                pass
            os._exit(0)
        threading.Timer(0.2, _die).start()

    def _proxy(self, upstream_path: str) -> None:
        host, port, scheme = _backend_parts()
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else None
        headers = {}
        for k in ("Content-Type", "Accept", "Authorization"):
            if self.headers.get(k):
                headers[k] = self.headers[k]
        if scheme == "https":
            import ssl
            conn = http.client.HTTPSConnection(host, port, timeout=600,
                                               context=ssl._create_unverified_context())
        else:
            conn = http.client.HTTPConnection(host, port, timeout=600)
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
        if path == "/_workswarm/status":
            return self._status()
        if path == "/_workswarm/shutdown":
            return self._shutdown()
        if path.startswith("/api/"):
            return self._proxy(self.path)
        # iframe 兼容：/cassie/<...> -> 后端 /<...>
        if path == "/cassie" or path.startswith("/cassie/"):
            rest = path[len("/cassie"):] or "/"
            return self._proxy(rest + (("?" + q) if q else ""))

        if HAS_WEB:
            rel = path.lstrip("/")
            if rel in ("", "index.html"):
                return self._send_bytes(200, (WEB / "index.html").read_bytes(), _ctype("index.html"))
            if self._static(WEB, rel):
                return
            # SPA 回退（前端路由）
            if "." not in Path(path).name:
                return self._send_bytes(200, (WEB / "index.html").read_bytes(), _ctype("index.html"))
            return self._send_bytes(404, b"not found", "text/plain")

        # 无 web/ 时回退到入口页壳子
        if path in ("/", "/index.html"):
            return self._send_bytes(200, (ROOT / "index.html").read_bytes(), _ctype("index.html"))
        if path.startswith("/assets/"):
            if self._static(ROOT, path.lstrip("/")):
                return
            return self._proxy(self.path)
        return self._send_bytes(404, b"not found", "text/plain")

    do_GET = _route

    def do_POST(self) -> None:  # noqa: N802
        self._route()

    def log_message(self, fmt, *args):  # noqa: A003
        print("[cassie-app]", self.address_string(), fmt % args, flush=True)


def main() -> None:
    print(f"[cassie-app] ROOT={ROOT} HAS_WEB={HAS_WEB} backend={BACKEND}", flush=True)
    threading.Thread(target=_ensure_backend_bg, daemon=True).start()
    srv = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"[cassie-app] listening http://{HOST}:{PORT} -> backend {BACKEND}", flush=True)
    try:
        srv.serve_forever()
    finally:
        try:
            if _child and _child.poll() is None:
                _child.terminate()
        except Exception:  # noqa: BLE001
            pass


if __name__ == "__main__":
    main()
