#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cassie-emergency-command-team —— 无 LLM 的专家团运行入口（核心子集）。

复用主仓 `backend/app/core` 的同一套算法（与 DEMO `/api/events` 数值一致），按 19 角色
映射跑一次：感知 → 威胁 → 路线 → 分流 → 分级 → 解释/记忆/广播（标注落地状态）。

用法：
    python run_team.py --floor 1 --x 34 --y 14 --severity 0.35 --crowd 1.0 --pretty
    python run_team.py --floor 2 --x 20 --y 9 --severity 0.85 --crowd 1.4
    python run_team.py --event event.json
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

# 本文件在 <repo>/ecosystem/agent-groups/cassie-emergency-command-team/run_team.py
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


def run_team(payload: dict, venue_path: str | None = None) -> dict:
    venue = load_venue(venue_path) if venue_path else load_venue(_DEFAULT_VENUE)
    run = DecisionRun(payload, venue)
    run.ensure_all()

    now = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds")
    result = run.base_result(str(payload.get("event_id", "team_cli")), now)
    main = result["plans"]["main"]

    roles = [
        {"role": "cdm-perception", "role_name": "环境感知融合（含威胁评估）", "status": "executed",
         "detail": f"受影响楼层 {run.win}、在楼 {run.people:.0f} 人、{len(venue.exits())} 个出口；危险半径 {result['threat']['radius']}m、暴露 {result['threat']['exposed']} 人"},
        {"role": "cdm-routing", "role_name": "路线规划(Dijkstra)", "status": "executed",
         "detail": f"可达 {run.routes_obs.get('routed')} 个区域，blocked {len(run.routes_obs.get('blocked_areas', []))}"},
        {"role": "cdm-plan-gen", "role_name": "方案生成(min-max)", "status": "executed",
         "detail": f"initial {result['plans']['initial_max_utilization']:.3f} → main {main['max_utilization']:.3f}"},
        {"role": "cdm-plan-compare", "role_name": "方案比选", "status": "executed",
         "detail": f"main {main['max_utilization']:.3f} / alt1 {result['plans']['alt1']['max_utilization']:.3f} / alt2 {result['plans']['alt2']['max_utilization']:.3f}"},
        {"role": "cdm-conflict", "role_name": "冲突消解", "status": "executed",
         "detail": "由 min-max 区域组转移承担（无独立接口）"},
        {"role": "leader", "role_name": "风险分级与分支(总控)", "status": "executed",
         "detail": f"level={result['risk']['level']} score={result['risk']['score']} 分支={'await_confirm(需人工确认)' if result['risk']['level']=='high' else 'auto_dispatch(自动下发)'}"},
        {"role": "cdm-explain", "role_name": "决策解释", "status": "executed",
         "detail": "由数值派生（无 LLM 模板；历史参照由 DEMO 运行时 /api/history 提供）"},
        {"role": "dsm-log", "role_name": "日志管理(L0)", "status": "executed", "detail": "运行时写入 raw_logs"},
        {"role": "dsm-summary", "role_name": "事件摘要(L1)", "status": "executed", "detail": "运行时写入 event_summaries"},
        {"role": "dsm-evolution", "role_name": "自演进", "status": "designed", "detail": "参数级简化实现（/api/drills）"},
        {"role": "dsm-history", "role_name": "历史学习(L3)", "status": "executed", "detail": "venue_profiles + /api/history"},
        {"role": "pas-copy", "role_name": "文案生成", "status": "executed", "detail": "pipeline.broadcast_text"},
        {"role": "pas-broadcast", "role_name": "广播播报", "status": "executed", "detail": "前端 speechSynthesis（依赖语音包）"},
        {"role": "pas-community", "role_name": "小区广播", "status": "simulated", "detail": "前端模拟通道"},
        {"role": "pas-device", "role_name": "设备发布", "status": "reserved", "detail": "P2 预留（无硬件）"},
        {"role": "pas-rescue-comm", "role_name": "救援通信", "status": "reserved", "detail": "P2 预留（未实现）"},
        {"role": "smh-standby", "role_name": "待机管理", "status": "executed", "detail": "前端状态灯 standby"},
        {"role": "smh-diag", "role_name": "互诊断", "status": "reserved", "detail": "P2 预留（部署形态）"},
        {"role": "smh-wake", "role_name": "唤醒", "status": "executed", "detail": "前端状态灯 awake/emergency/recovering"},
    ]

    return {
        "team": "cassie-emergency-command-team",
        "created_at": now,
        "roles": roles,
        "result": result,
        "boundary": {
            "runtime_executed": [r["role"] for r in roles if r["status"] == "executed"],
            "designed_or_simulated": [r["role"] for r in roles if r["status"] != "executed"],
        },
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="CASSIE 应急疏散指挥团（无 LLM 运行入口）")
    ap.add_argument("--venue", help="venue JSON 路径（默认用主仓内置 venue_school.json）")
    ap.add_argument("--event", help="事件 JSON 文件")
    ap.add_argument("--floor", type=int, default=1)
    ap.add_argument("--x", type=float, default=34.0)
    ap.add_argument("--y", type=float, default=14.0)
    ap.add_argument("--type", default="fire", choices=["fire", "panic", "gas", "explosion", "chemical"])
    ap.add_argument("--severity", type=float, default=0.35)
    ap.add_argument("--crowd", type=float, default=1.0)
    ap.add_argument("--development-speed", dest="development_speed", type=float, default=0.2)
    ap.add_argument("--floors", type=int, nargs="*")
    ap.add_argument("--pretty", action="store_true")
    a = ap.parse_args(argv)

    if a.event:
        payload = json.loads(Path(a.event).read_text(encoding="utf-8"))
    else:
        payload = {"floor": a.floor, "x": a.x, "y": a.y, "type": a.type,
                   "severity": a.severity, "crowd_scale": a.crowd,
                   "development_speed": a.development_speed}
        if a.floors:
            payload["floors"] = a.floors

    out = run_team(payload, a.venue)
    json.dump(out, sys.stdout, ensure_ascii=False, indent=2 if a.pretty else None)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
