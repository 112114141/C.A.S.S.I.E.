# WorkSwarm 应用市场启动验收（脚本化，可复现）

GUI 找入口容易超时；WorkSwarm 的 WebChannel 暴露 `app_market.*`，直接 RPC 更稳、可复现。

## 前置
- 应用已登记（app-builder 的 `publish.mjs` 或 `app_market.publish`）。
- WebChannel：`ws://127.0.0.1:19000/ws`（端口见 `~/.jiuwenswarm/run/extension-cli-gateway-*.json` 或 `netstat`）。
- Node ≥ 22（自带全局 `WebSocket`），不需要额外依赖。

## RPC 序列
```js
// 连上后等 connection.ack，再发 {type:'req', id, method, params}
app_market.list   {}                                  // -> {items:[{app_id,name,version,...}]}
app_market.start  {app_id}                            // -> {instance_id, port, state:'running', url, web_url}
app_market.stop   {app_id, instance_id}               // -> {stopped:true}   ← 只传 app_id 会报 "instance_id is required"
```
验证：`curl http://127.0.0.1:<port>/index.html`、代理路径（如 `/cassie/`）、`/api/health` 都应 200；
CDP 截图确认页面渲染、状态灯在线；`stop` 后端口应关闭（`netstat` 无监听）。

## 两个必踩的坑（真机上踩过）
1. **服务端必须放 `scripts/app_server.py`**：市场约定“发现 `scripts/app_server.py` 才运行该脚本”，
   否则退化为**纯静态托管**——入口页能开，但 `/api/*`、`/cassie/*` 全 404，页面显示“后端未连接”。
2. **`ROOT` 要自适应**：脚本在 `scripts/` 下时 `Path(__file__).parent` 指向 `scripts`，找不到 `index.html`，
   表现为“端口在 LISTENING 但 curl 返回 000（接受连接后立刻断开）”。用：
   ```python
   _HERE = Path(__file__).resolve().parent
   ROOT = _HERE if (_HERE / "index.html").is_file() else _HERE.parent
   ```

## 验收判据（写进交付记录）
- `start` 返回 `state=running` + `port`；三条 URL 均 200；截图可见页面；
- `stop` 返回 `stopped:true` 且端口释放；
- 若失败，先看 `app_market.list` 的 `detail` 字段与 `~/.jiuwenswarm/app_market/apps/<app_id>/` 日志。
