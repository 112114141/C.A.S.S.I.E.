"""DSM 记忆底座（规格 7.4 降级实现）：SQLite 四层。

L0 raw_logs          每条轨迹原始记录
L1 event_summaries   事件完成后规则摘要
L2 structured_decisions 结构化决策 JSON
L3 venue_profiles    场所画像（历史最大人流/最大利用率/平均疏散时长/拥堵出口）

说明：L3 为对齐分层的简化实现；若后续接入官方 JiuwenMemory，可在此文件替换存储层。
"""
from __future__ import annotations

import json
import os
import sqlite3
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional

# 默认落在 backend/app/data（与 venue_school.json 同目录）；
# 容器部署时用 CASSIE_DB_PATH 指到挂载卷（避免 volume 遮蔽镜像内的场所数据）
DB_PATH = Path(os.environ.get("CASSIE_DB_PATH")
               or Path(__file__).resolve().parent.parent / "data" / "cassie_memory.db")
DB_PATH.parent.mkdir(parents=True, exist_ok=True)
_lock = threading.Lock()

SCHEMA = """
CREATE TABLE IF NOT EXISTS raw_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id TEXT NOT NULL, step INTEGER, agent TEXT, action TEXT, tool TEXT,
    thought TEXT, observation TEXT, ts TEXT
);
CREATE TABLE IF NOT EXISTS event_summaries (
    event_id TEXT PRIMARY KEY, venue_id TEXT, type TEXT, floor INTEGER, severity REAL,
    risk_level TEXT, people REAL, max_util REAL, est_time REAL, created_at TEXT
);
CREATE TABLE IF NOT EXISTS structured_decisions (
    event_id TEXT PRIMARY KEY, plan_id TEXT, payload TEXT, created_at TEXT
);
CREATE TABLE IF NOT EXISTS venue_profiles (
    venue_id TEXT PRIMARY KEY, events INTEGER, max_people REAL, max_util REAL,
    avg_time REAL, top_congested_exit TEXT, updated_at TEXT
);
CREATE TABLE IF NOT EXISTS audit (
    id INTEGER PRIMARY KEY AUTOINCREMENT, event_id TEXT, ts TEXT, action TEXT,
    operator TEXT, plan_id TEXT, reason TEXT
);
"""


def _conn() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with _lock, _conn() as conn:
        conn.executescript(SCHEMA)
    print(f"[memory] sqlite ready: {DB_PATH}", flush=True)


def log_raw(event_id: str, step: Dict[str, Any]) -> None:
    with _lock, _conn() as conn:
        conn.execute(
            "INSERT INTO raw_logs(event_id, step, agent, action, tool, thought, observation, ts)"
            " VALUES (?,?,?,?,?,?,?,?)",
            (event_id, step.get("step"), step.get("agent"), step.get("action"),
             step.get("tool"), step.get("thought"),
             json.dumps(step.get("observation"), ensure_ascii=False), step.get("ts")),
        )


def list_raw(event_id: str) -> List[dict]:
    with _lock, _conn() as conn:
        rows = conn.execute(
            "SELECT step, agent, action, tool, thought, observation, ts FROM raw_logs"
            " WHERE event_id=? ORDER BY id", (event_id,)).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        try:
            d["observation"] = json.loads(d["observation"]) if d["observation"] else None
        except json.JSONDecodeError:
            pass
        out.append(d)
    return out


def save_summary(event_id: str, summary: Dict[str, Any]) -> None:
    with _lock, _conn() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO event_summaries(event_id, venue_id, type, floor, severity,"
            " risk_level, people, max_util, est_time, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (event_id, summary.get("venue_id"), summary.get("type"), summary.get("floor"),
             summary.get("severity"), summary.get("risk_level"), summary.get("people"),
             summary.get("max_util"), summary.get("est_time"), summary.get("created_at")),
        )


def save_decision(event_id: str, plan_id: str, payload: Dict[str, Any], created_at: str) -> None:
    with _lock, _conn() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO structured_decisions(event_id, plan_id, payload, created_at)"
            " VALUES (?,?,?,?)",
            (event_id, plan_id, json.dumps(payload, ensure_ascii=False), created_at),
        )


def add_audit(event_id: str, action: str, operator: str, plan_id: Optional[str],
              reason: Optional[str], ts: str) -> None:
    with _lock, _conn() as conn:
        conn.execute(
            "INSERT INTO audit(event_id, ts, action, operator, plan_id, reason) VALUES (?,?,?,?,?,?)",
            (event_id, ts, action, operator, plan_id, reason),
        )


def list_audit(event_id: str) -> List[dict]:
    with _lock, _conn() as conn:
        rows = conn.execute(
            "SELECT ts, action, operator, plan_id, reason FROM audit WHERE event_id=? ORDER BY id",
            (event_id,)).fetchall()
    return [dict(r) for r in rows]


def update_profile(venue_id: str, people: float, max_util: float, est_time: float,
                   congested_exit: Optional[str], now: str) -> None:
    with _lock, _conn() as conn:
        row = conn.execute("SELECT * FROM venue_profiles WHERE venue_id=?", (venue_id,)).fetchone()
        if row is None:
            conn.execute(
                "INSERT INTO venue_profiles(venue_id, events, max_people, max_util, avg_time,"
                " top_congested_exit, updated_at) VALUES (?,1,?,?,?,?,?)",
                (venue_id, people, max_util, est_time, congested_exit, now),
            )
        else:
            n = int(row["events"]) + 1
            avg = (float(row["avg_time"] or est_time) * (n - 1) + est_time) / n
            conn.execute(
                "UPDATE venue_profiles SET events=?, max_people=MAX(max_people,?),"
                " max_util=MAX(max_util,?), avg_time=?, top_congested_exit=?, updated_at=?"
                " WHERE venue_id=?",
                (n, people, max_util, avg, congested_exit or row["top_congested_exit"], now, venue_id),
            )


def get_profile(venue_id: str) -> Optional[dict]:
    with _lock, _conn() as conn:
        row = conn.execute("SELECT * FROM venue_profiles WHERE venue_id=?", (venue_id,)).fetchone()
    return dict(row) if row else None


def last_summary(venue_id: str, exclude: Optional[str] = None) -> Optional[dict]:
    sql = "SELECT * FROM event_summaries WHERE venue_id=?"
    args: List[Any] = [venue_id]
    if exclude:
        sql += " AND event_id<>?"
        args.append(exclude)
    sql += " ORDER BY created_at DESC LIMIT 1"
    with _lock, _conn() as conn:
        row = conn.execute(sql, args).fetchone()
    return dict(row) if row else None


def list_history(limit: int = 20) -> List[dict]:
    with _lock, _conn() as conn:
        rows = conn.execute(
            "SELECT * FROM event_summaries ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
        profiles = {r["venue_id"]: dict(r) for r in
                    conn.execute("SELECT * FROM venue_profiles").fetchall()}
    out = []
    for r in rows:
        d = dict(r)
        d["profile"] = profiles.get(d["venue_id"])
        out.append(d)
    return out