#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cassie-evacuation-router —— 把 CASSIE 的防踩踏分流算法封装成独立可用的 CLI 技能。

不依赖 FastAPI、不依赖 LLM：只吃「venue.json + 事件参数」，吐出三套疏散方案（main/alt1/alt2）
与风险分级。算法直接复用主仓 `backend/app/core`（graph / split_flow / threat_model /
risk_rules / pipeline），与 DEMO 运行时是同一套 `DecisionRun`，因此同一输入得到同一组数值。

用法示例：
    python skill.py --event event.json
    python skill.py --floor 1 --x 34 --y 14 --type fire --severity 0.35 --crowd 1.0
    python skill.py --venue custom_venue.json --floor 2 --x 20 --y 9 --severity 0.85 --crowd 1.4
    python skill.py --floor 1 --x 34 --y 14 --severity 0.35 --pretty

输出：JSON（event 输入回显 + threat + plans[main/alt1/alt2] + risk）。
退出码：0 成功；非 0 表示参数或运算错误。
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

# 本文件位于 <repo>/ecosystem/skills/cassie-evacuation-router/skill.py
# parents[0]=技能目录, [1]=skills, [2]=ecosystem, [3]=仓库根
_HERE = Path(__file__).resolve().parent
_BUNDLED_CORE = _HERE / "_core"
_BUNDLED_VENUE = _HERE / "data" / "venue_school.json"
if (_BUNDLED_CORE / "pipeline.py").is_file():
    # 自包含模式（分发/独立部署）：算法内核随包内嵌
    if str(_HERE) not in sys.path:
        sys.path.insert(0, str(_HERE))
    from _core.pipeline import DecisionRun  # noqa: E402
    from _core.venue import load_venue  # noqa: E402
    _DEFAULT_VENUE = str(_BUNDLED_VENUE)
else:
    # 仓库模式：复用 backend/app/core
    _BACKEND = _HERE.parents[3] / "backend"
    if str(_BACKEND) not in sys.path:
        sys.path.insert(0, str(_BACKEND))
    from app.core.pipeline import DecisionRun  # noqa: E402
    from app.core.venue import load_venue  # noqa: E402
    _DEFAULT_VENUE = str(_BACKEND / "app" / "data" / "venue_school.json")


def run_evacuation(payload: dict, venue_path: str | None = None) -> dict:
    """纯函数入口：给定事件 payload，返回完整决策结果（可直接被其它代码 import 复用）。"""
    venue = load_venue(venue_path) if venue_path else load_venue(_DEFAULT_VENUE)
    run = DecisionRun(payload, venue)
    run.ensure_all()
    now = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds")
    return run.base_result(str(payload.get("event_id", "skill_cli")), now)


def _payload_from_args(a: argparse.Namespace) -> dict:
    payload: dict = {
        "floor": a.floor,
        "x": a.x,
        "y": a.y,
        "type": a.type,
        "severity": a.severity,
        "crowd_scale": a.crowd,
        "development_speed": a.development_speed,
    }
    if a.floors:
        payload["floors"] = a.floors
    return payload


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="CASSIE 防踩踏分流技能（独立 CLI，无 LLM / 无 Web 依赖）")
    ap.add_argument("--venue", help="venue JSON 路径（默认用主仓内置 backend/app/data/venue_school.json）")
    ap.add_argument("--event", help="事件 JSON 文件（含 floor/x/y/type/severity/crowd_scale/development_speed/floors）")
    ap.add_argument("--floor", type=int, default=1, help="起火/事发楼层")
    ap.add_argument("--x", type=float, default=34.0, help="事发点 x 坐标（米）")
    ap.add_argument("--y", type=float, default=14.0, help="事发点 y 坐标（米）")
    ap.add_argument("--type", default="fire",
                    choices=["fire", "panic", "gas", "explosion", "chemical"])
    ap.add_argument("--severity", type=float, default=0.35, help="严重度 0–1")
    ap.add_argument("--crowd", type=float, default=1.0, help="人流倍率 crowd_scale，默认 1.0")
    ap.add_argument("--development-speed", dest="development_speed", type=float, default=0.2,
                    help="发展速度 0–1")
    ap.add_argument("--floors", type=int, nargs="*",
                    help="受影响楼层，如 --floors 1 2；缺省按火源层上下自动取窗")
    ap.add_argument("--pretty", action="store_true", help="缩进输出，便于人读")
    a = ap.parse_args(argv)

    if a.event:
        payload = json.loads(Path(a.event).read_text(encoding="utf-8"))
    else:
        payload = _payload_from_args(a)

    result = run_evacuation(payload, a.venue)
    json.dump(result, sys.stdout, ensure_ascii=False, indent=2 if a.pretty else None)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
