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

DOCS = ["architecture.md", "deployment.md", "technical_solution.md", "operations.md"]
MIN_DOC_BYTES = 2000
MAX_VIDEO_BYTES = 500 * 1024 * 1024
PPT_MIN_SLIDES, PPT_MAX_SLIDES = 10, 25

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
    """(relative path inside package, source path)."""
    items: list[tuple[str, Path]] = [("README.md", REPO / "README.md"),
                                     ("LICENSE", REPO / "LICENSE"),
                                     ("NOTICE", REPO / "NOTICE"),
                                     ("THIRD_PARTY.md", REPO / "THIRD_PARTY.md")]
    for d in DOCS:
        items.append((f"docs/{d}", REPO / "docs" / d))
    items.append(("ecosystem/ecosystem_report.md", REPO / "ecosystem" / "ecosystem_report.md"))
    items.append(("presentation/defense.pptx", REPO / "presentation" / "defense.pptx"))
    items.append(("demo/demo_video.mp4", REPO / "demo" / "demo_video.mp4"))
    for extra in ("demo/README.md", "demo/sample_data.md"):
        items.append((extra, REPO / extra))
    shots = REPO / "demo" / "screenshots"
    if shots.is_dir():
        for f in sorted(shots.glob("*.jpg")):
            items.append((f"demo/screenshots/{f.name}", f))

    # 生态资产（备稿）随提交包分发：skills / swarm-skill / agent-groups / plugins / experts / connectors
    eco = REPO / "ecosystem"
    skip_parts = {"__pycache__", ".pytest_cache", ".git"}
    if eco.is_dir():
        for f in sorted(eco.rglob("*")):
            if not f.is_file() or f.name == ".gitignore":
                continue
            if any(part in skip_parts for part in f.parts):
                continue
            rel = str(f.relative_to(REPO)).replace("\\", "/")
            if rel == "ecosystem/ecosystem_report.md":
                continue  # 已单独登记
            items.append((rel, f))

    # 企业部署模板（部署方案可复现，评委会看）
    deploy = REPO / "deploy"
    if deploy.is_dir():
        for f in sorted(deploy.rglob("*")):
            if not f.is_file() or f.name == ".gitignore":
                continue
            if any(part in skip_parts for part in f.parts):
                continue
            items.append((str(f.relative_to(REPO)).replace("\\", "/"), f))
    return items


def ppt_slides(path: Path) -> int | None:
    try:
        from pptx import Presentation  # type: ignore

        return len(Presentation(str(path)).slides)
    except Exception:  # noqa: BLE001
        return None


def check(items: list[tuple[str, Path]]) -> list[str]:
    problems: list[str] = []
    for rel, src in items:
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
    for rel in ASSET_SENTINELS:
        if not (REPO / rel).exists():
            problems.append(f"MISSING_ASSET  {rel}")
    return problems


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
    copied = 0
    for rel, src in items:
        if not src.exists():
            continue
        dst = out / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        copied += 1
    print(f"[pkg] 已复制 {copied} 个文件到 {out}")

    structure = "\n".join(
        sorted(str(p.relative_to(out)).replace("\\", "/") for p in out.rglob("*") if p.is_file())
    )
    print("[pkg] 包内结构：")
    print(structure)
    print("\n[pkg] 官方要求：目录名 DEMO-团队名称-作品名称；必交 README.md / docs(3篇) / "
          "ecosystem/ecosystem_report.md / presentation/defense.pptx / demo/demo_video.mp4")
    return 0


if __name__ == "__main__":
    sys.exit(main())