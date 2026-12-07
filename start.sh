#!/usr/bin/env bash
# CASSIE 本地一键启动（开发模式）
set -e
ROOT="$(cd "$(dirname "$0")" && pwd)"
echo "[CASSIE] 启动后端 8000 ..."
(cd "$ROOT/backend" && .venv/Scripts/python.exe -m uvicorn app.main:app --reload --port 8000) &
echo "[CASSIE] 启动前端 5173 ..."
(cd "$ROOT/frontend" && npm run dev) &
wait
