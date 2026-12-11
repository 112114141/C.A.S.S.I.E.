# C.A.S.S.I.E. 单镜像部署：多阶段（Node 构建前端 → Python 运行后端 + 静态托管）
# 构建上下文必须是仓库根目录：
#   docker build -f backend/Dockerfile -t cassie-demo:0.6.0 .

# ---------- 阶段 1：前端构建 ----------
FROM node:22-alpine AS ui
WORKDIR /ui
COPY frontend/package.json frontend/package-lock.json* ./
RUN npm ci || npm install
COPY frontend/ ./
RUN npm run build

# ---------- 阶段 2：后端运行时 ----------
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONPATH=/repo/backend \
    CASSIE_NO_LLM=true

WORKDIR /repo

# curl 仅用于 HEALTHCHECK；装完即删 apt 缓存
RUN apt-get update \
 && apt-get install -y --no-install-recommends curl \
 && rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt /repo/backend/requirements.txt
RUN pip install --no-cache-dir -r /repo/backend/requirements.txt \
    -i https://pypi.tuna.tsinghua.edu.cn/simple

COPY backend/app /repo/backend/app
# 后端用 StaticFiles 托管 ../frontend/dist，保持与仓库一致的目录布局
COPY --from=ui /ui/dist /repo/frontend/dist

# SQLite 记忆库落在 /repo/backend/app/data，compose 里挂 volume 持久化
VOLUME ["/repo/backend/app/data"]

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
  CMD curl -fsS http://127.0.0.1:8000/api/health || exit 1

CMD ["python", "-m", "uvicorn", "app.main:app", \
     "--app-dir", "/repo/backend", "--host", "0.0.0.0", "--port", "8000"]