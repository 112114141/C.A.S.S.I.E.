---
name: cassie-demo-playbook
description: >-
  CASSIE（楼宇应急疏散决策 DEMO）及同类"3D 可视化 + 事件链路 + 企业部署"项目的演示与排障手册。
  当任务涉及：3D/Three.js(@react-three/fiber) 页面点击后 canvas 白屏、3D 交互不稳定、r3f 相机/材质问题；
  需要用 CDP 直连 Chrome 逐帧抓屏并把操作录成带中文字幕的 1080P 演示视频（ffmpeg 烧字幕）；
  或为 FastAPI 后端补齐企业级运维（/healthz /readyz /metrics、请求 ID、可选 Token、请求体上限、非 root 容器、nginx SSE 反代、SQLite 在线备份、30 分钟稳定性压测）时使用。
  即使没有显式说"演示/运维"，只要在给竞赛/客户做可交付的 DEMO（录屏、截图、PPT 换图、压测、备份、上生产），也务必参考本 Skill。
description_cn: CASSIE 演示与排障：r3f 白屏定位与回退、CDP 逐帧录屏+ffmpeg 烧字幕、FastAPI 企业运维骨架。
---

# CASSIE 演示与排障手册

面向"评委/客户要看得到、跑得起来、放心上生产"的 DEMO 收尾。三条主线，按需读对应参考文件：

| 场景 | 先读 | 关键结论（一句话） |
| --- | --- | --- |
| 3D 页面点击/交互后 canvas 变白、其余 DOM 正常 | `references/r3f-canvas-white-screen.md` | 先**移除交互保稳定**，再用模块常量固定 `camera/style/gl/dpr`，绝不靠 setState 驱动 Canvas 内 props |
| 要录一段最新界面的演示视频/批量截图 | `references/cdp-record-video.md` + `scripts/record_frames.ps1` + `scripts/make_video.py` | CDP 抓帧带真实时间戳 → ffmpeg VFR concat + 烧中文字幕（`subtitles=...:force_style`） |
| 后端要能上生产（探针/监控/备份/压测/安全） | `references/fastapi-ops-skeleton.md` + `scripts/backup_db.py` | healthz/readyz/metrics 三件套 + 非 root 容器 + nginx SSE 关缓冲 + 备份/压测脚本 |
| 要把 bug/修复反馈给 openJiuwen 上游 | `references/upstream-contribution.md` | 先 issue 后 PR；gh api --input 规避命令行长度、LF 保持最小 diff、签 CLA + sign-off |
| 要把网页应用装进 WorkSwarm 应用市场并验证 | `references/app-market-acceptance.md` | app_market.list→stop(带 instance_id)→start；服务端放 scripts/app_server.py；ROOT 自适应 |

## 工作方式

1. **先确认要交付什么**：录屏、截图、PPT、压测报告、备份策略、还是上生产（compose/nginx/systemd）。
2. **读对应 reference**，按其中"定位步骤 / 模板 / 踩坑"执行，不要凭空发明。
3. **脚本优先**：录屏用 `scripts/record_frames.ps1`（参数化），合成用 `scripts/make_video.py`，备份用 `scripts/backup_db.py`，避免每个项目重造。
4. **验证再汇报**：截图/视频必须抽帧目检（画面无白屏、文字可读、字幕不溢出）；运维接口必须 curl 实测（healthz/readyz/metrics 返回符合预期）；pytest 全绿再交付。

## 铁律

- **稳定性优先于炫技**：任何可能导致页面白屏/黑屏的交互，先回退到稳定版本，再把问题列为"已知限制"，绝不带病交付。
- **不虚构**：视频/截图必须是真实跑通的界面；指标/数值来自接口返回，不做静态贴图。
- **时区与时间**：审计/日志时间带 `+08:00` 偏移，视频字幕与画面动作对齐。

## 参考文件

- `references/r3f-canvas-white-screen.md` — 3D 白屏症状、根因、CDP 定位、已验证修复顺序
- `references/cdp-record-video.md` — CDP 直连 Chrome 逐帧录制 + ffmpeg 烧中文字幕完整流程与 Windows 踩坑
- `references/fastapi-ops-skeleton.md` — FastAPI 企业运维骨架（探针/指标/中间件/非root/compose/nginx/备份/压测）
- `scripts/record_frames.ps1` — 录屏抓帧模板（PowerShell + CDP）
- `scripts/make_video.py` — 帧序列 → 带字幕 1080P MP4
- `scripts/backup_db.py` — SQLite 在线备份 + 完整性校验 + 保留 N 份
- `references/upstream-contribution.md` — 向 openJiuwen 上游提 issue/PR 的实战流程（gh api --input、LF 保持、CLA/sign-off）
- `references/app-market-acceptance.md` — WorkSwarm 应用市场启动验收（app_market.list/start/stop、scripts/app_server.py 约定、ROOT 自适应）
