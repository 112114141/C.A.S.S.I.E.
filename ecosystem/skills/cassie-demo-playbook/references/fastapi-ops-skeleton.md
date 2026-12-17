# FastAPI 企业级运维骨架（可直接抄）

## 1. 三个探针/指标端点
- `GET /api/healthz` → 存活：`{"status":"alive","uptime_s":...}`（不查外部依赖）。
- `GET /api/readyz` → 就绪：venue 可加载 + DB 可读写才 200，否则 503；body 带 `venue/db/ui` 明细。
- `GET /metrics` → Prometheus 文本：`cassie_up`、uptime、`http_requests_total{method,status,route}`、延迟 sum/count、引擎计数、降级、LLM 配置。
实现要点：模块级 `Counter` + 中间件累加；路由模板用 `request.scope['route'].path` 避免高基数。

## 2. 中间件（一个 http middleware 全做）
- `X-Request-ID`：透传或生成（`uuid4().hex[:12]`），写回响应头。
- 请求体上限：`Content-Length > CASSIE_MAX_BODY_BYTES` → 413。
- 可选 Token：`CASSIE_API_TOKEN` 非空时 `/api/*` 需 `X-API-Token` 或 `Authorization: Bearer`；**探针/指标/health 豁免**。
- 访问日志：`CASSIE_LOG_JSON=true` 打单行 JSON（ts/request_id/method/path/route/status/duration_ms/client）。
config 新增：`api_token/log_level/log_json/max_body_bytes`（保持 `CASSIE_` 前缀，注意别读宿主通用变量）。

## 3. 非 root 容器（Dockerfile）
```
RUN useradd --create-home --uid 10001 cassie && mkdir -p /data && chown -R cassie:cassie /repo /data
USER cassie
```
不要声明 `VOLUME`（匿名卷会复用旧数据遮蔽镜像新文件）。HEALTHCHECK 用 python urllib 打 `/api/healthz`（不装 curl，避免 apt 源受限卡死）。

## 4. 生产 compose（deploy/docker-compose.prod.yml）
- `ports: ["127.0.0.1:8000:8000"]`（只本机，外层 nginx 反代）
- `logging: json-file {max-size:10m,max-file:3}`、`deploy.resources.limits {cpus,memory}`、`security_opt: no-new-privileges`
- healthcheck 打 healthz；`restart: unless-stopped`；DB 用命名卷 `/data`。

## 5. Nginx 反代（deploy/nginx/cassie.conf）
- TLS1.2/1.3 + HSTS + X-Content-Type-Options/X-Frame-Options + gzip。
- **SSE 必关缓冲**：`location ~ ^/api/events/[^/]+/stream$ { proxy_buffering off; proxy_cache off; proxy_read_timeout 3600s; add_header X-Accel-Buffering no; }`。
- 探针/指标 location `access_log off`。

## 6. SQLite 在线备份（scripts/backup_db.py）
- `sqlite3.connect(src).backup(dst_conn)`（WAL 安全，不停服）；**必须显式 close**（Windows 否则 rename 报占用）。
- `PRAGMA integrity_check` 校验后原子 `tmp.replace(dst)`；保留最近 N 份；失败退出码 1 供 cron 告警。

## 7. 稳定性压测（scripts/stress_test.py）
- 串行/窗口模式跑 ≥N 次事件，轮询详情到终态，统计成功率/P95/引擎/主方案利用率，输出 JSON+JSONL。
- 高风险场景自动 `POST /confirm {action: approve}`。
- 冒烟：`--count 2 --interval 0`；验收：`--count 20 --interval 90`（≈30 分钟）。

## 8. 运维手册
`docs/operations.md` 写全：拓扑、配置项表、启动/停止/升级/回滚、探针与监控告警、日志、备份恢复（RPO/RTO）、安全（最小权限/Token/CORS/TLS）、容量、多建筑接入、排障表。
