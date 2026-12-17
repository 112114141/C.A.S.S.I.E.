# -*- coding: utf-8 -*-
"""30 分钟稳定性压测（比赛 P0：≥20 次事件无崩溃）。

示例：
    python scripts/stress_test.py --count 20 --interval 90        # 约 30 分钟
    python scripts/stress_test.py --count 2 --interval 0          # 冒烟
    python scripts/stress_test.py --duration 1800 --count 20      # 30 分钟窗口内至少 20 次
    python scripts/stress_test.py --high --count 5               # 高风险场景（自动确认）

流程：POST /api/events → 轮询 GET /api/events/{id} 到终态 → 记录耗时/步数/引擎。
输出：stdout 汇总 + <out>/stress_YYYYmmdd_HHMMSS.json（汇总）与 .jsonl（每事件一行）。
退出码：0 全部 dispatched；1 有失败（可用于 CI/cron 告警）。
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

TERMINAL = {"dispatched", "rejected", "expired", "error"}

LOW = {"venue_id": "venue_school", "type": "fire", "floor": 1, "x": 8.75, "y": 9.5,
       "severity": 0.35, "crowd_scale": 1.0, "development_speed": 0.2, "floors": [1, 2]}
HIGH = {"venue_id": "venue_school", "type": "fire", "floor": 2, "x": 23.7, "y": 19.0,
        "severity": 0.85, "crowd_scale": 1.4, "development_speed": 0.7, "floors": [2, 3]}


def _req(method: str, url: str, body: dict | None = None, timeout: float = 30.0) -> dict:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Content-Type": "application/json"} if data else {})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8")
    return json.loads(raw) if raw else {}


def run_once(base: str, payload: dict, high: bool, poll_timeout: float, confirm_operator: str) -> dict:
    t0 = time.time()
    created = _req("POST", base + "/api/events", payload)
    eid = created["event_id"]
    state = created.get("state", "running")
    confirmed = False
    detail = {}
    while time.time() - t0 < poll_timeout:
        detail = _req("GET", base + f"/api/events/{eid}")
        state = detail.get("state") or state
        if high and state == "awaiting_confirm" and not confirmed:
            try:
                _req("POST", base + f"/api/events/{eid}/confirm",
                     {"action": "approve", "operator": confirm_operator, "plan_id": "main"})
                confirmed = True
            except urllib.error.HTTPError:
                pass
        if state in TERMINAL:
            break
        time.sleep(1.0)
    dt = time.time() - t0
    steps = detail.get("steps")
    steps_n = steps if isinstance(steps, int) else len(steps or [])
    risk = (detail.get("risk") or {}).get("level")
    plans = detail.get("plans") or {}
    main = (plans.get("main") or {}).get("max_utilization") if isinstance(plans, dict) else None
    return {"event_id": eid, "state": state, "ok": state == "dispatched",
            "elapsed_s": round(dt, 2), "steps": steps_n, "risk": risk,
            "main_utilization": main, "confirmed": confirmed}


def main() -> int:
    ap = argparse.ArgumentParser(description="CASSIE 稳定性压测")
    ap.add_argument("--base", default="http://127.0.0.1:8000", help="服务地址")
    ap.add_argument("--count", type=int, default=20, help="最少事件数（默认 20）")
    ap.add_argument("--interval", type=float, default=90.0, help="两次事件间隔秒（默认 90，20 次≈30 分钟）")
    ap.add_argument("--duration", type=float, default=0.0, help="总时长窗口秒（>0 时在该窗口内循环，至少 count 次）")
    ap.add_argument("--high", action="store_true", help="高风险场景（自动确认）")
    ap.add_argument("--poll-timeout", type=float, default=300.0, help="单事件最长等待秒")
    ap.add_argument("--operator", default="stress-robot", help="高风险确认操作人")
    ap.add_argument("--out", default=str(Path(__file__).resolve().parents[1] / "stress_logs"))
    a = ap.parse_args()
    base = a.base.rstrip("/")
    payload = HIGH if a.high else LOW

    # 预检
    try:
        health = _req("GET", base + "/api/health")
    except Exception as exc:  # noqa: BLE001
        print(f"[stress] 服务不可达：{type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    print(f"[stress] target={base} version={health.get('version')} no_llm={health.get('no_llm')} "
          f"count>={a.count} interval={a.interval}s duration={a.duration}s high={a.high}")

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d_%H%M%S")
    jsonl = out / f"stress_{stamp}.jsonl"
    results: list[dict] = []
    t_start = time.time()
    i = 0
    while True:
        if len(results) >= a.count and (a.duration <= 0 or time.time() - t_start >= a.duration):
            break
        if a.duration > 0 and time.time() - t_start >= a.duration and len(results) >= a.count:
            break
        i += 1
        try:
            r = run_once(base, payload, a.high, a.poll_timeout, a.operator)
        except Exception as exc:  # noqa: BLE001
            r = {"event_id": None, "state": "client_error", "ok": False,
                 "elapsed_s": 0, "steps": 0, "error": f"{type(exc).__name__}: {exc}"}
        results.append(r)
        with jsonl.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        print(f"[stress] #{i} state={r['state']} ok={r['ok']} {r['elapsed_s']}s steps={r['steps']} "
              f"risk={r.get('risk')} main={r.get('main_utilization')}")
        if a.duration > 0 and time.time() - t_start >= a.duration:
            break
        if a.interval > 0 and i < a.count:
            time.sleep(a.interval)

    total = len(results)
    ok_n = sum(1 for r in results if r["ok"])
    elapsed = [r["elapsed_s"] for r in results if r["ok"]]
    summary = {
        "started_at": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(t_start)),
        "finished_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "wall_seconds": round(time.time() - t_start, 1),
        "target": base, "high_risk": a.high,
        "total": total, "ok": ok_n, "failed": total - ok_n,
        "success_rate": round(ok_n / total, 4) if total else 0,
        "elapsed_s": {"min": round(min(elapsed), 2) if elapsed else None,
                      "avg": round(statistics.mean(elapsed), 2) if elapsed else None,
                      "p95": round(sorted(elapsed)[int(len(elapsed) * 0.95) - 1], 2) if len(elapsed) >= 2 else None,
                      "max": round(max(elapsed), 2) if elapsed else None},
        "states": {s: sum(1 for r in results if r["state"] == s) for s in {r["state"] for r in results}},
        "log": str(jsonl),
    }
    summary_path = out / f"stress_{stamp}.json"
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print("[stress] summary:", json.dumps(summary, ensure_ascii=False))
    return 0 if ok_n == total else 1


if __name__ == "__main__":
    raise SystemExit(main())