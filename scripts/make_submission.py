# -*- coding: utf-8 -*-
"""Assemble the official DEMO submission folder from this repository.

Usage:
    python scripts/make_submission.py                # -> ../DEMO-四校联盟CASSIE-C.A.S.S.I.E
    python scripts/make_submission.py --out D:/tmp/pkg
    python scripts/make_submission.py --check-only   # only validate, do not copy
"""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
TEAM = "四校联盟CASSIE"
WORK = "C.A.S.S.I.E."
PKG_NAME = f"DEMO-{TEAM}-{WORK}"

DOCS = ["architecture.md", "technical_solution.md", "deployment.md", "operations.md",
        "decisions.md", "events_pipeline.md", "floorplan_extraction.md", "references.md",
        "reference_numbers.md"]
MIN_DOC_BYTES = 2000
MAX_VIDEO_BYTES = 500 * 1024 * 1024
PPT_MIN_SLIDES, PPT_MAX_SLIDES = 10, 25

# 复赛硬性规则：提交的作品包不得包含任何代码类文件，源码统一托管到 GitHub。
# 下面两类命中任意一项即视为违规（CODE_IN_PKG）。
FORBIDDEN_EXT = {
    ".py", ".pyc", ".pyo", ".ipynb",
    ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".vue", ".svelte",
    ".html", ".htm", ".css", ".scss", ".less",
    ".sh", ".ps1", ".bat", ".cmd", ".fish",
    ".sql", ".yml", ".yaml", ".toml", ".cfg", ".conf", ".service", ".example",
    ".ini", ".log", ".lock", ".env", ".dockerfile",
}
FORBIDDEN_NAMES = {
    "dockerfile", "package.json", "package-lock.json", "pnpm-lock.yaml",
    "requirements.txt", "pyproject.toml", "setup.py", "makefile", "procfile",
}
# 允许的扩展名白名单（文档 / 演示 / 媒体 / 许可）
ALLOWED_EXT = {".md", ".pptx", ".mp4", ".jpg", ".jpeg", ".png", ".svg", ""}

# 生态资产哨兵：缺一项就报 MISSING_ASSET（资产备稿随提交包一起交付）
ASSET_SENTINELS = [
    "ecosystem/ASSETS.md",
    "ecosystem/skills/cassie-evacuation-router/SKILL.md",
    "ecosystem/skills/cassie-evacuation-router/skill.py",
    "ecosystem/swarm-skill/cassie-emergency-swarm/SKILL.md",
    "ecosystem/agent-groups/cassie-emergency-command-team/manifest.json",
    "ecosystem/agent-groups/cassie-emergency-command-team/run_team.py",
    "ecosystem/plugins/cassie-emergency-toolkit/manifest.json",
    "ecosystem/experts/cassie-evacuation-expert/manifest.json",
    "ecosystem/experts/cassie-evacuation-expert/persona/cassie-evacuation-expert.md",
    "ecosystem/connectors/cassie-venue-connector/convert.py",
    "ecosystem/workswarm-app/cassie-app/index.html",
    "ecosystem/workswarm-app/cassie-app/app_server.py",
    "ecosystem/workswarm-app/cassie-app/assets/app-icon.png",
    "ecosystem/skills/floorplan-to-building-model/SKILL.md",
    "ecosystem/skills/floorplan-to-building-model/scripts/gen_venue_template.py",
]


def collect_files() -> list[tuple[str, Path]]:
    """(relative path inside package, source path).

    白名单式收集：只放文档 / 演示 / 媒体 / 许可，绝不放任何代码、配置或脚本。
    全部源码统一托管在 GitHub 仓库（见包内 SOURCE_CODE.md）。
    """
    items: list[tuple[str, Path]] = [("README.md", REPO / "README.md"),
                                     ("LICENSE", REPO / "LICENSE"),
                                     ("NOTICE", REPO / "NOTICE"),
                                     ("THIRD_PARTY.md", REPO / "THIRD_PARTY.md")]
    for d in DOCS:
        items.append((f"docs/{d}", REPO / "docs" / d))
    # README 内嵌的架构图（图像资产，非代码）
    items.append(("docs/architecture.svg", REPO / "docs" / "architecture.svg"))
    # 生态资产说明（仅 Markdown 文档，资产源码见仓库）
    items.append(("ecosystem/ASSETS.md", REPO / "ecosystem" / "ASSETS.md"))
    items.append(("ecosystem/ecosystem_report.md", REPO / "ecosystem" / "ecosystem_report.md"))
    # 部署说明（仅 README 文档，不含 compose/nginx/systemd 等配置代码）
    items.append(("deploy/README.md", REPO / "deploy" / "README.md"))
    items.append(("presentation/defense.pptx", REPO / "presentation" / "defense.pptx"))
    items.append(("demo/demo_video.mp4", REPO / "demo" / "demo_video.mp4"))
    for extra in ("demo/README.md", "demo/sample_data.md"):
        items.append((extra, REPO / extra))
    shots = REPO / "demo" / "screenshots"
    if shots.is_dir():
        for f in sorted(shots.glob("*.jpg")):
            items.append((f"demo/screenshots/{f.name}", f))
    return items


def source_code_doc() -> str:
    """生成 SOURCE_CODE.md 正文：源码仓库地址、目录映射与复赛约定。"""
    import subprocess

    try:
        commit = subprocess.check_output(["git", "-C", str(REPO), "rev-parse", "HEAD"],
                                         text=True).strip()
    except Exception:  # noqa: BLE001
        commit = "(见仓库 main 最新提交)"
    return f"""# 源码托管说明（复赛要求）

> 按复赛规则，本提交包**不含任何代码类文件**；全部源码、配置与构建脚本统一托管在 GitHub 仓库。

## 仓库地址

- GitHub：<https://github.com/112114141/C.A.S.S.I.E.>
- 主干分支：`main`　｜　本包对应提交：`{commit}`

```bash
git clone https://github.com/112114141/C.A.S.S.I.E..git
cd C.A.S.S.I.E. && git checkout {commit}
```

> 若仓库尚不可访问，请以团队提供的公开镜像为准；本包内文档、演示视频、PPT 与截图不依赖仓库即可阅读。

## 本包内容与仓库目录的对应关系

| 本包路径 | 内容 | 仓库对应位置 |
| --- | --- | --- |
| `README.md` | 项目总览 / 快速开始 | 仓库根 `README.md` |
| `docs/*.md` | 架构、技术方案、部署、运维、决策、事件流水线、平面图提取、参考资料 | 仓库 `docs/` |
| `ecosystem/ASSETS.md` | 生态资产登记表（Skill / SwarmSkill / 插件 / 专家 / 专家团 / 连接器 / 应用） | 仓库 `ecosystem/ASSETS.md` |
| `ecosystem/ecosystem_report.md` | 生态资产总报告（含上游 issue/PR） | 仓库 `ecosystem/ecosystem_report.md` |
| `deploy/README.md` | 企业级部署方案说明 | 仓库 `deploy/` |
| `presentation/defense.pptx` | 答辩演示文稿 | 仓库 `presentation/defense.pptx` |
| `demo/demo_video.mp4` | 演示视频（4:31 / 1080P） | 仓库 `demo/demo_video.mp4` |
| `demo/screenshots/01–15` | 当前界面实拍截图 | 仓库 `demo/screenshots/` |

## 仓库内源码目录（供评委查阅）

- `backend/`　FastAPI + openjiuwen（agent-core）+ SQLite，含算法核心 `backend/app/core/` 与 Agent 编排 `backend/app/agents/`
- `frontend/`　Vite + React + TypeScript + Three.js
- `deploy/`　compose.prod / nginx / systemd / env 模板
- `scripts/`　压测、备份、打包等工具脚本
- `ecosystem/`　Skill / SwarmSkill / 插件 / 专家 / 专家团 / 连接器 / 应用 全部源码
"""


def ppt_slides(path: Path) -> int | None:
    try:
        from pptx import Presentation  # type: ignore

        return len(Presentation(str(path)).slides)
    except Exception:  # noqa: BLE001
        return None


def check(items: list[tuple[str, Path]]) -> list[str]:
    problems: list[str] = []
    for rel, src in items:
        # 复赛硬性规则：包内不得出现任何代码类文件
        ext = Path(rel).suffix.lower()
        if ext in FORBIDDEN_EXT or Path(rel).name.lower() in FORBIDDEN_NAMES:
            problems.append(f"CODE_IN_PKG  {rel}（禁止：提交包不得含代码类文件）")
        elif ext not in ALLOWED_EXT:
            problems.append(f"UNDECLARED_EXT  {rel}（扩展名 {ext} 未在白名单内）")
        if not src.exists():
            problems.append(f"MISSING  {rel}  <- {src}")
            continue
        size = src.stat().st_size
        if rel.startswith("docs/") and size < MIN_DOC_BYTES:
            problems.append(f"THIN     {rel}  ({size} B, 疑似空壳)")
        if rel.endswith(".mp4") and size > MAX_VIDEO_BYTES:
            problems.append(f"TOO_BIG  {rel}  ({size / 1024 / 1024:.0f} MB > 500 MB)")
        if rel.endswith(".pptx"):
            n = ppt_slides(src)
            if n is None:
                problems.append(f"PPT_ERR  {rel}（无法解析页数）")
            elif not (PPT_MIN_SLIDES <= n <= PPT_MAX_SLIDES):
                problems.append(f"PPT_PAGES {rel}（{n} 页，要求 {PPT_MIN_SLIDES}–{PPT_MAX_SLIDES}）")
    # 资产哨兵仍校验仓库内是否齐备（资产源码留在仓库，不进包）
    for rel in ASSET_SENTINELS:
        if not (REPO / rel).exists():
            problems.append(f"MISSING_ASSET  {rel}（仓库内缺失，需补回）")
    return problems


def scan_package_dir(out: Path) -> list[str]:
    """打包后二次扫描输出目录，确认真的不含代码类文件。"""
    bad: list[str] = []
    for p in out.rglob("*"):
        if not p.is_file():
            continue
        ext = p.suffix.lower()
        if ext in FORBIDDEN_EXT or p.name.lower() in FORBIDDEN_NAMES:
            bad.append(str(p.relative_to(out)).replace("\\", "/"))
    return bad


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(REPO.parent / PKG_NAME))
    ap.add_argument("--check-only", action="store_true")
    args = ap.parse_args()
    out = Path(args.out).resolve()

    items = collect_files()
    problems = check(items)
    print(f"[pkg] 目标目录：{out}")
    print(f"[pkg] 待打包文件：{len(items)} 个")
    for rel, src in items:
        state = "OK " if src.exists() else "MISS"
        print(f"  {state} {rel}")

    if problems:
        print("\n[pkg] 校验问题：")
        for p in problems:
            print("  -", p)
    else:
        print("\n[pkg] 校验通过（视频/PPT 若尚未生成会在此列出 MISSING）")

    if args.check_only:
        return 0 if not problems else 1

    # copy only existing files, keep official structure
    out.mkdir(parents=True, exist_ok=True)
    copied = 0
    for rel, src in items:
        if not src.exists():
            continue
        dst = out / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        copied += 1
    # 生成源码托管说明（含当前提交哈希）
    (out / "SOURCE_CODE.md").write_text(source_code_doc(), encoding="utf-8")
    copied += 1
    print(f"[pkg] 已复制 {copied} 个文件到 {out}")

    bad = scan_package_dir(out)
    if bad:
        print("[pkg] 严重：包内仍含代码类文件，请修正：")
        for b in bad:
            print("  -", b)
        return 2
    print("[pkg] 代码类文件扫描：0 个（符合复赛“提交包不放代码”要求）")

    structure = "\n".join(
        sorted(str(p.relative_to(out)).replace("\\", "/") for p in out.rglob("*") if p.is_file())
    )
    print("[pkg] 包内结构：")
    print(structure)
    print("\n[pkg] 官方要求：目录名 DEMO-团队名称-作品名称；必交 README.md / docs(3篇) / "
          "ecosystem/ecosystem_report.md / presentation/defense.pptx / demo/demo_video.mp4")
    print("[pkg] 复赛补充要求：提交包不含代码类文件，源码统一托管 GitHub（见 SOURCE_CODE.md）")
    return 0


if __name__ == "__main__":
    sys.exit(main())