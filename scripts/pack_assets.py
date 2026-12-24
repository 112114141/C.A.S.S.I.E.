# -*- coding: utf-8 -*-
"""把生态资产打成可分发 zip（自包含 core + 数据 + 安装说明），并做解压冒烟。

产物目录：D:/CodeArtsAgent/agent/_dist_assets/（仓库外，不入库）
运行：python scripts/pack_assets.py
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
OUT = REPO.parent / "_dist_assets"

SKIP_DIRS = {"__pycache__", ".pytest_cache", ".git", "logs"}

ASSETS = [
    ("cassie-evacuation-router", "ecosystem/skills/cassie-evacuation-router", "skill"),
    ("cassie-emergency-swarm", "ecosystem/swarm-skill/cassie-emergency-swarm", "swarmskill"),
    ("cassie-emergency-toolkit", "ecosystem/plugins/cassie-emergency-toolkit", "plugin"),
    ("cassie-evacuation-expert", "ecosystem/experts/cassie-evacuation-expert", "expert"),
    ("cassie-emergency-command-team", "ecosystem/agent-groups/cassie-emergency-command-team", "group"),
    ("cassie-app", "ecosystem/workswarm-app/cassie-app", "app"),
    ("floorplan-to-building-model", "ecosystem/skills/floorplan-to-building-model", "floorplan"),
]

INSTALL = {
    "skill": """# 安装（Skill）
1. 解压到 `~/.jiuwenswarm/agent/workspace/skills/cassie-evacuation-router/`
2. 重启 WorkSwarm（或新开对话）
3. 直接对话即可触发，或命令行：`python skill.py --floor 1 --x 8.75 --y 9.5 --severity 0.35`
自包含：`_core/` + `data/venue_school.json` 随包，无需 CASSIE 仓库。
""",
    "swarmskill": """# 安装（SwarmSkill 文档型）
1. 解压到 `~/.jiuwenswarm/agent/workspace/skills/cassie-emergency-swarm/`
2. 重启 WorkSwarm；阅读 `SKILL.md` / `workflow.md` / `example_run.md`
""",
    "plugin": """# 安装（插件 / 能力扩展包）
用 WorkSwarm 自带运行时执行：
```python
import jiuwenswarm.server.runtime.extension_package_manager as epm
epm.import_plugin_package({"path": r"<解压目录>/cassie-emergency-toolkit"})
```
重启 WorkSwarm → 新对话输入区勾选「CASSIE 应急工具包」。
命令行自测：`python examples/run_toolkit.py`（需 openjiuwen）。
""",
    "expert": """# 安装（专家 / agent_template）
```python
import jiuwenswarm.server.runtime.extension_package_manager as epm
epm.import_agent_template({"path": r"<解压目录>/cassie-evacuation-expert"})
```
重启 WorkSwarm → 智能体中心「我的专家」。
""",
    "group": """# 安装（专家团 / agent_group，19 角色）
```python
import jiuwenswarm.server.runtime.extension_package_manager as epm
epm.import_agent_group({"path": r"<解压目录>/cassie-emergency-command-team"})
```
重启 WorkSwarm → 专家 →「我的专家 → 专家团」。
命令行自测：`python run_team.py --floor 2 --x 23.7 --y 19 --severity 0.85 --crowd 1.4`
自包含：`_core/` + `data/venue_school.json` 随包。
""",
    "app": """# 安装（WorkSwarm 应用：CASSIE 决策台，自托管前端 + 自动拉起后端）

1. 应用已内置前端（`web/`，预构建 dist）；启动时若本机无 CASSIE 后端，会**自动拉起**
   仓库内 `backend/`（用其 `.venv` 的 python 跑 `uvicorn app.main:app`），并把 `/api/*` 同源代理到它。
2. 若后端在别处/公网：设 `CASSIE_BACKEND=http://<host>:8000`（此时不自动拉起）；
   也可用 `CASSIE_BACKEND_DIR` 指定后端目录、`CASSIE_PYTHON` 指定解释器、`CASSIE_AUTOSTART=0` 关自启。
3. 市场登记：入口 `index.html`；服务端 `scripts/app_server.py`（读 `WORKSWARM_APP_HOST/PORT`，
   停止走 `POST /_workswarm/shutdown`）。
4. 应用服务端仅依赖 Python 标准库、无需 npm；后端依赖见仓库 `backend/requirements.txt`。
   纯裸机（无本机 backend、无公网后端）时界面能打开但数据未连接，需按第 2 条指定后端。
""",
    "floorplan": """# 安装（Skill：平面图 → 楼体模型）
1. 解压到 `~/.jiuwenswarm/agent/workspace/skills/floorplan-to-building-model/`
2. 重启 WorkSwarm（或新开对话）
3. 提供楼层平面图（图片 / PDF）与层数，按 SKILL.md 输出标准 venue JSON 并可生成 2D / 3D 视图
自包含：`scripts/`（gen_venue_template.py / validate_venue.py / render_preview.html）+ `references/` + `assets/icon.png`
""",
}


def add_tree(zf: zipfile.ZipFile, root: Path, prefix: str) -> int:
    n = 0
    for p in sorted(root.rglob("*")):
        if p.is_dir() or any(part in SKIP_DIRS for part in p.parts):
            continue
        if p.name == ".gitignore":
            continue
        if p.suffix.lower() in (".log", ".pyc"):  # 运行日志/字节码不分发
            continue
        zf.write(p, f"{prefix}/{p.relative_to(root).as_posix()}")
        n += 1
    return n


def smoke(kind: str, work: Path, py: str, ws: str) -> str:
    if kind == "skill":
        out = subprocess.run([py, str(work / "skill.py"), "--floor", "1", "--x", "8.75", "--y", "9.5",
                              "--severity", "0.35"], capture_output=True, text=True, encoding="utf-8")
        d = json.loads(out.stdout.strip().splitlines()[-1])
        return f"skill main={d['plans']['main']['max_utilization']:.5f} risk={d['risk']['level']}"
    if kind == "group":
        out = subprocess.run([py, str(work / "run_team.py"), "--floor", "2", "--x", "23.7", "--y", "19",
                              "--severity", "0.85", "--crowd", "1.4"], capture_output=True, text=True,
                             encoding="utf-8")
        d = json.loads(out.stdout.strip().splitlines()[-1])
        return f"team main={d['result']['plans']['main']['max_utilization']:.5f} roles={len(d['roles'])}"
    if kind == "plugin":
        script = work / "_smoke_plugin.py"
        script.write_text(
            "from openjiuwen.harness.resources import find_plugin_manifest, load_plugin_package\n"
            f"m = find_plugin_manifest(r'{work}')\n"
            "s = load_plugin_package(m)\n"
            "print('PLUGIN_OK', s.id, len(s.tools))\n",
            encoding="utf-8",
        )
        out = subprocess.run([ws, str(script)], capture_output=True, text=True, encoding="utf-8")
        return (out.stdout.strip().splitlines() or ["PLUGIN_FAIL"])[-1]
    if kind == "expert":
        import json as _json
        mf = work / "manifest.json"
        ok = mf.is_file()
        if ok:
            d = _json.loads(mf.read_text(encoding="utf-8"))
            persona_dir = work / "persona"
            ok = d.get("package_type") == "agent_template" and persona_dir.is_dir() and any(persona_dir.glob("*.md"))
        return f"expert manifest/persona ok={ok}"
    if kind == "app":
        ok = ((work / "index.html").is_file() and (work / "app_server.py").is_file()
              and (work / "assets" / "app-icon.png").is_file())
        return f"app files ok={ok} (标准应用: 入口+服务端+图标)"
    if kind == "floorplan":
        ok = ((work / "scripts" / "gen_venue_template.py").is_file()
              and (work / "scripts" / "validate_venue.py").is_file()
              and (work / "assets" / "icon.png").is_file())
        return f"floorplan files ok={ok} (模板生成+校验+图标)"
    return "docs only"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    py = str(REPO / "backend" / ".venv" / "Scripts" / "python.exe")
    ws = r"D:\HUAWEI\WorkSwarm\resources\backend\workswarm.exe"
    report = []
    for name, rel, kind in ASSETS:
        src = REPO / rel
        zip_path = OUT / f"{name}.zip"
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            files = add_tree(zf, src, name)
            zf.writestr(f"{name}/INSTALL.md", INSTALL[kind])
            for legal in ("LICENSE", "NOTICE", "THIRD_PARTY.md"):
                lp = REPO / legal
                if lp.is_file():
                    zf.writestr(f"{name}/{legal}", lp.read_bytes())
        with tempfile.TemporaryDirectory() as td:
            with zipfile.ZipFile(zip_path) as zf:
                zf.extractall(td)
            work = Path(td) / name
            try:
                result = smoke(kind, work, py, ws)
            except Exception as e:  # noqa: BLE001
                result = f"SMOKE FAIL {type(e).__name__}: {e}"
        size = zip_path.stat().st_size / 1024
        report.append((name, files, size, result))
    print(f"{'asset':34} {'files':>5} {'KB':>7}  smoke")
    for name, files, size, result in report:
        print(f"{name:34} {files:5d} {size:7.1f}  {result}")
    (OUT / "MANIFEST.md").write_text(
        "# CASSIE 生态资产分发包（本机打包，未发布 Hub）\n\n"
        + "\n".join(f"- `{n}.zip`：{f} 个文件，{s:.0f} KB — {r}" for n, f, s, r in report)
        + "\n\n安装说明见每个 zip 内的 `INSTALL.md`。\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()