# C.A.S.S.I.E. 单镜像部署：多阶段（Node 构建前端 → Python 运行后端 + 静态托管）
# 构建上下文必须是仓库根目录：
#   docker build -f backend/Dockerfile -t cassie-demo:0.11.0 .

# ---------- 阶段 1：前端构建 ----------
FROM node:22-alpine AS ui
WORKDIR /ui
COPY frontend/package.json frontend/package-lock.json* ./
# 国内镜像源：构建不依赖外网 registry
RUN npm config set registry https://registry.npmmirror.com \
 && (npm ci || npm install)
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

# 不装 curl（apt 依赖 debian 源，网络受限时会挂）：HEALTHCHECK 用 python 自带 urllib
COPY backend/requirements.txt /repo/backend/requirements.txt
RUN pip install --no-cache-dir -r /repo/backend/requirements.txt \
    -i https://pypi.tuna.tsinghua.edu.cn/simple

COPY backend/app /repo/backend/app
# 后端用 StaticFiles 托管 ../frontend/dist，保持与仓库一致的目录布局
COPY --from=ui /ui/dist /repo/frontend/dist

# 注意：不声明 VOLUME —— 匿名卷会在容器重建时复用旧数据、遮蔽镜像内新文件
# （曾导致 venue_school.json 更新后容器里仍是旧数据）。记忆库由 compose 的
# 命名卷 cassie_data + CASSIE_DB_PATH=/data/... 持久化，与镜像数据互不遮蔽。

# 以非 root 用户运行（企业部署最小权限）；/data 为 SQLite 记忆库挂载点
RUN useradd --create-home --uid 10001 cassie \
 && mkdir -p /data \
 && chown -R cassie:cassie /repo /data
USER cassie

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/healthz', timeout=4).status == 200 else 1)"

CMD ["python", "-m", "uvicorn", "app.main:app", \
     "--app-dir", "/repo/backend", "--host", "0.0.0.0", "--port", "8000"]