# 第三方组件与许可证（THIRD_PARTY）

本作品自身以 Apache-2.0 发布。主要第三方组件如下（以各自 LICENSE 为准）：

| 组件 | 版本 | 许可证 | 用途 |
| --- | --- | --- | --- |
| openjiuwen (agent-core) | 0.1.22 | Apache-2.0 | Agent / 工作流 / 工具运行时 |
| FastAPI / Starlette | 见 requirements | MIT / BSD-3-Clause | 后端 API |
| Uvicorn | 见 requirements | BSD-3-Clause | ASGI 服务器 |
| Pydantic / pydantic-settings | 见 requirements | MIT | 配置与校验 |
| React / React DOM | 见 package.json | MIT | 前端框架 |
| Vite | 见 package.json | MIT | 前端构建 |
| three.js / @react-three/fiber / @react-three/drei | 见 package.json | MIT | 3D 可视化 |
| SQLite（Python 内置 sqlite3） | — | Public Domain | 本地记忆库 |

完整依赖清单：
- Python：`backend/requirements.txt`
- 前端：`frontend/package.json`（及 `package-lock.json`）

说明：本项目未复制第三方源码到自有目录（openjiuwen 通过 pip 依赖引入）；
如再分发，请保留各依赖自身的 LICENSE 与版权声明。
