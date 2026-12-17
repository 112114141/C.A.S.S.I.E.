# CASSIE 企业部署包（deploy/）

| 文件 | 用途 |
| --- | --- |
| `docker-compose.prod.yml` | 生产单机编排：非 root、日志轮转、资源限制、健康检查、仅监听 127.0.0.1 |
| `.env.production.example` | 生产环境变量模板（含安全/日志/LLM 开关） |
| `nginx/cassie.conf` | Nginx 反代：HTTPS/HSTS/安全头/gzip/**SSE 关闭缓冲**/探针免日志 |
| `systemd/cassie.service` | 非容器部署（systemd）示例 |

## 最快上线（Docker）

```bash
cd deploy
cp .env.production.example .env.production   # 改 CASSIE_CORS_ORIGINS / API_KEY / API_TOKEN
docker compose -f docker-compose.prod.yml --env-file .env.production up -d --build
curl -fsS http://127.0.0.1:8000/api/healthz
curl -fsS http://127.0.0.1:8000/api/readyz
```

然后把 `nginx/cassie.conf` 的 `server_name`/证书换成你的域名，`nginx -t && nginx -s reload`。

## 运维手册

部署拓扑、配置项、升级回滚、备份恢复、监控告警、日志、安全、容量与排障，见 **`docs/operations.md`**。