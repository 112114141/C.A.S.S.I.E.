# CASSIE 运维手册（企业部署）

> 适用对象：学校/园区/工厂的 IT 运维。目标：**可部署、可监控、可备份、可升级、可排障**。
> 相关文件：`deploy/`（compose/nginx/systemd/env 模板）、`scripts/backup_db.py`、`backend/app/main.py`（探针与指标）。

## 1. 部署拓扑

```
浏览器 ──HTTPS──▶ Nginx(TLS/HSTS/gzip) ──HTTP──▶ CASSIE 单容器(127.0.0.1:8000)
                                                   ├─ FastAPI（/api、/docs）
                                                   ├─ 前端静态（frontend/dist，同端口）
                                                   └─ SQLite（命名卷 cassie_data:/data）
Prometheus ──▶ /metrics（内网）
备份任务 ──▶ scripts/backup_db.py ──▶ backups/*.db
```

三种形态：
1. **生产（推荐）**：`deploy/docker-compose.prod.yml` + `deploy/nginx/cassie.conf`。
2. **非容器**：`deploy/systemd/cassie.service`（内网机器、无 Docker）。
3. **演示/开发**：仓库根 `docker compose up -d --build` 或 `uvicorn app.main:app --port 8000`。

## 2. 配置项（全部 `CASSIE_` 前缀）

优先级：`CASSIE_*` 环境变量 > `backend/.env` > 代码默认值。**生产用 env 文件/compose 注入，不把密钥写进镜像。**

| 变量 | 默认 | 说明 |
| --- | --- | --- |
| `CASSIE_NO_LLM` | true | true=无模型（WorkflowAgent+规则，数值不减）；false=接 LLM（ReActAgent） |
| `CASSIE_ENGINE` | auto | auto/react/workflow/rule（auto：ReAct 优先，失败逐级降级） |
| `CASSIE_MODEL_PROVIDER` / `CASSIE_API_BASE` / `CASSIE_API_KEY` / `CASSIE_MODEL_NAME` | — | OpenAI 兼容 LLM 配置（`NO_LLM=false` 时必填） |
| `CASSIE_LLM_SSL_VERIFY` | true | 仅本地自签证书调试时设 false（生产保持 true） |
| `CASSIE_DB_PATH` | backend/app/data/cassie_memory.db | SQLite 位置；容器固定 `/data/cassie_memory.db` |
| `CASSIE_CORS_ORIGINS` | 本地白名单 | 生产填真实域名（逗号分隔） |
| `CASSIE_API_TOKEN` | 空 | 非空时 `/api/*` 需 `X-API-Token` 或 `Authorization: Bearer`（探针/指标豁免） |
| `CASSIE_LOG_LEVEL` | info | debug/info/warning/error |
| `CASSIE_LOG_JSON` | false | true=单行 JSON 访问日志（ELK/Loki 采集） |
| `CASSIE_MAX_BODY_BYTES` | 2000000 | 请求体上限，超出 413（与 Nginx `client_max_body_size` 对齐） |
| `CASSIE_PORT` | 8000 | 仅本机 uvicorn 使用 |

## 3. 启动 / 停止 / 升级 / 回滚

**启动（Docker 生产）**
```bash
cd deploy && cp .env.production.example .env.production   # 修改域名/密钥
docker compose -f docker-compose.prod.yml --env-file .env.production up -d --build
curl -fsS http://127.0.0.1:8000/api/healthz   # 存活
curl -fsS http://127.0.0.1:8000/api/readyz    # 就绪（venue+DB）
```

**停止 / 重启**
```bash
docker compose -f docker-compose.prod.yml stop
docker compose -f docker-compose.prod.yml restart cassie
```

**升级（标准流程）**
1. 备份：`python scripts/backup_db.py --keep 7`（或 `docker exec cassie python - <<` 内联备份，见 §6）。
2. 拉新代码 → `docker compose -f docker-compose.prod.yml build`。
3. `docker compose -f docker-compose.prod.yml up -d`（滚动替换，健康检查通过才算成功）。
4. 验证：`/api/health`、`/api/readyz`、`/metrics`、前端首屏 + 场景 A/B。
5. 失败回滚：`image: cassie-demo:<旧tag>` 改回并 `up -d`；DB 用备份恢复（§6）。

**数据与镜像分离**：卷只挂 `/data`（记忆库），`venue_school.json` 在镜像内；升级镜像不会丢数据，也不会被旧卷遮蔽（Dockerfile 已移除 VOLUME 声明，历史坑见 `docs/decisions.md §13`）。

## 4. 健康探针与监控

| 端点 | 用途 | 成功 |
| --- | --- | --- |
| `GET /api/health` | 业务健康（版本/引擎/LLM/生态计数/ops 配置） | 200 |
| `GET /api/healthz` | **liveness**（进程活着） | 200 `{"status":"alive"}` |
| `GET /api/readyz` | **readiness**（venue 可加载 + SQLite 可写） | 200；未就绪 503 |
| `GET /metrics` | Prometheus 文本 | 200 |

- Docker：`HEALTHCHECK` 用 `/api/healthz`（已在 Dockerfile/compose 配置）。
- K8s：`livenessProbe` 用 `/api/healthz`、`readinessProbe` 用 `/api/readyz`。
- Nginx：`/api/healthz`、`/api/readyz`、`/metrics` 已免鉴权并关闭访问日志。

**Prometheus 抓取示例**
```yaml
scrape_configs:
  - job_name: cassie
    metrics_path: /metrics
    static_configs:
      - targets: ["10.0.0.12:8000"]
```

指标：`cassie_up`、`cassie_uptime_seconds`、`cassie_http_requests_total{method,status,route}`、
`cassie_http_request_duration_seconds_sum/count`、`cassie_engine_tool_calls_last`、
`cassie_engine_model_calls_last`、`cassie_engine_degraded`、`cassie_llm_configured`。

**建议告警**（按需调阈值）
```yaml
- alert: CassieDown
  expr: up{job="cassie"} == 0   # 或 cassie_up == 0
  for: 2m
- alert: CassieNotReady
  expr: probe_success{job="cassie-readyz"} == 0   # 用 blackbox_exporter 探 /api/readyz
  for: 5m
- alert: CassieDegraded
  expr: cassie_engine_degraded == 1
  for: 10m
- alert: CassieErrorRate
  expr: sum(rate(cassie_http_requests_total{status=~"5.."}[5m])) > 0.05
  for: 5m
```
> 说明：`/metrics` 为进程内累计，重启归零；长期趋势用 Prometheus 自身存储。

## 5. 日志

- 访问日志：`uvicorn` stdout（容器 `docker logs cassie`）；`CASSIE_LOG_JSON=true` 时单行 JSON：
  `{"ts","request_id","method","path","route","status","duration_ms","client"}`。
- 请求追踪：响应头 `X-Request-ID`（客户端可传，服务端透传/生成）。
- 日志轮转：compose 已配 `json-file max-size=10m max-file=3`；非容器用 logrotate：
  ```
  /var/log/cassie/*.log { daily rotate 14 compress missingok notifempty }
  ```
- 采集：Loki/ELK 直接读容器日志；K8s 用 stdout 采集。告警建议：错误日志关键字 `ERROR|Traceback`。

## 6. 备份与恢复

**备份（在线，WAL 安全）**
```bash
# 宿主机（DB 在挂载目录）
python scripts/backup_db.py --db /var/lib/cassie/cassie_memory.db --out /var/backups/cassie --keep 14

# 容器内（DB 在命名卷 /data）
docker exec cassie python -c "import sqlite3; s=sqlite3.connect('/data/cassie_memory.db'); d=sqlite3.connect('/tmp/b.db'); s.backup(d); d.close(); s.close()"
docker cp cassie:/tmp/b.db ./backups/cassie_$(date +%Y%m%d_%H%M%S).db
```
脚本会做 `PRAGMA integrity_check` 校验并保留最近 N 份。

**计划任务**
- Linux：`0 2 * * * cd /opt/cassie && .venv/bin/python scripts/backup_db.py --keep 14 >> /var/log/cassie/backup.log 2>&1`
- Windows：任务计划程序 → 每日 02:00 → `powershell -c "cd D:\cassie; .\backend\.venv\Scripts\python.exe scripts\backup_db.py --keep 14"`

**恢复**
```bash
docker compose -f docker-compose.prod.yml stop cassie
docker run --rm -v cassie_data:/data -v $PWD/backups:/b alpine sh -c "cp /b/cassie_YYYYmmdd_HHMMSS.db /data/cassie_memory.db"
docker compose -f docker-compose.prod.yml start cassie
curl -fsS http://127.0.0.1:8000/api/readyz
```
RPO=备份间隔（建议 ≤24h，重要时段 1h）；RTO≈重启 30s + 恢复拷贝（库为 MB 级）。

## 7. 安全

- **最小权限**：容器内以 `cassie`(uid 10001) 运行，`no-new-privileges`；systemd 单元含 `ProtectSystem=full`/`PrivateTmp`。
- **暴露面**：容器只绑 `127.0.0.1:8000`，仅 Nginx 对外；`/docs` 可按需在 Nginx 屏蔽。
- **鉴权**：设置 `CASSIE_API_TOKEN` 后，业务 `/api/*` 必须带 Token；探针/指标豁免（供内网监控）。Token 放 secret/环境变量，不入镜像、不入仓库。
- **CORS**：生产只填真实域名，不要 `*`。
- **TLS**：Nginx 启用 TLS1.2/1.3、HSTS、`X-Content-Type-Options`、`X-Frame-Options`；证书用正式 CA 或内网 CA。
- **请求限制**：`CASSIE_MAX_BODY_BYTES` 与 Nginx `client_max_body_size` 一致（2MB）。
- **数据合规**：真实平面图不入库（只提交派生 JSON）；生产接入真实建筑需数据授权、审计留痕（`audit` 表已记录确认/驳回操作人）。
- **依赖**：`openjiuwen==0.1.22` 锁定；升级前读 release notes，先在测试环境验证。

## 8. 容量与性能

- 单实例：FastAPI + 单线程事件编排（`orchestrator` 串行跑算法），并发事件会排队；建议**单实例 ≤10 并发事件**（DEMO 场景单用户）。
- SSE：每个打开的事件页 1 条连接；Nginx `keepalive 32`，SSE location 已关闭 buffering。
- SQLite：WAL 模式，单写多读；LF 事件量（每秒 1–2 条轨迹）足够；量大时按 §9 升级外部库。
- 资源：prod compose 限制 2 CPU / 1GB；实测空载 <120MB。
- 扩容：无状态（除 SQLite），可多实例 + 共享 DB（需把 memory 层换成 PostgreSQL，见 §9）。

## 9. 多建筑接入（学校/工厂复制部署）

1. **准备建筑数据**：按 `venue_school.json` 结构准备 `floors[].nodes/edges/areas`（房间/门/走廊/楼梯/出口容量），可用
   `ecosystem/connectors/cassie-venue-connector/convert.py` 校验并规范化草稿（`--in draft.json --out venue.json`）。
2. **替换数据**：把新 `venue.json` 放到 `backend/app/data/`，并把 `venue.py` 的默认文件名/或通过部署时替换
   `venue_school.json`（同名替换最省事）；工厂场景建议同时改 `name`、`size_m`、出口容量、`fire_load_kg`。
3. **验证**：`curl -X POST /api/algo/plans` 用新建筑跑一次，检查 `blocked_areas` 与主方案利用率合理；再跑场景 A/B。
4. **界面**：前端场所名、楼层数与 `venue` 数据自动渲染；如多建筑并存，建议一建筑一实例（当前版本单 venue）。
5. **限制**：没有图纸自动识别/建模向导；复杂厂区需要按车间/设备手工建模（1–2 周）。

## 10. 排障速查

| 现象 | 排查 |
| --- | --- |
| 容器起不来 / unhealthy | `docker logs cassie`；`/api/healthz`；端口占用；卷权限（非 root uid 10001 对 /data 可写） |
| `/api/readyz` 503 | `venue_error`/`db_error` 字段；venue JSON 是否损坏；`/data` 是否可写 |
| 页面空白 | 前端 dist 是否构建（镜像内 `/repo/frontend/dist`）；Nginx 静态/反代路径 |
| 事件一直 running | `/api/engine` 看 `llm_error`；LLM 网关不可达时会降级，等待 10–20s；`/metrics` 看请求 |
| SSE 不逐帧 | Nginx 是否对该 location 关闭 `proxy_buffering`（见 nginx 配置） |
| 401 | 设置了 `CASSIE_API_TOKEN`，请求需带 `X-API-Token`/Bearer |
| 413 | 请求体超过 `CASSIE_MAX_BODY_BYTES` / Nginx `client_max_body_size` |
| 备份失败 | 源 DB 是否存在；磁盘空间；`PRAGMA integrity_check` 输出 |
| 升级后数据未变 | 是否误挂旧匿名卷（本版本 Dockerfile 已移除 VOLUME；确认只用命名卷 `/data`） |

## 11. 变更与发布

- 变更前：备份 + 记录镜像 tag/commit；变更后：`/api/readyz` + 场景 A/B 冒烟 + `/metrics` 观察 10 分钟。
- 回滚：镜像 tag 回退 + DB 备份恢复（§6）。
- 压测：`python scripts/stress_test.py --count 20 --interval 90`（30 分钟 ≥20 事件，输出 JSON 日志）。