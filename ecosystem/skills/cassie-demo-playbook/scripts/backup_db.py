# -*- coding: utf-8 -*-
"""SQLite 在线备份（企业运维）。

用法：
    python scripts/backup_db.py                          # 备份默认库到 ./backups，保留 7 份
    python scripts/backup_db.py --db backend/app/data/cassie_memory.db --keep 14
    python scripts/backup_db.py --list                   # 列出已有备份

特性：
- 使用 sqlite3 在线备份 API（WAL 安全，不停服务）
- 备份后 PRAGMA integrity_check 校验
- 自动保留最近 N 份（默认 7），旧文件删除
- 退出码：0 成功；1 失败（可按 cron/计划任务告警）

恢复（停服后）：
    docker compose stop cassie
    cp backups/cassie_YYYYmmdd_HHMMSS.db <数据卷>/cassie_memory.db
    docker compose start cassie
"""
from __future__ import annotations

import argparse
import shutil
import sqlite3
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
DEFAULT_DB = REPO / "backend" / "app" / "data" / "cassie_memory.db"


def _list(backup_dir: Path) -> list[Path]:
    return sorted(backup_dir.glob("cassie_*.db"), key=lambda p: p.stat().st_mtime, reverse=True)


def backup(db: Path, out_dir: Path, keep: int) -> Path:
    if not db.is_file():
        raise FileNotFoundError(f"DB 不存在：{db}")
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d_%H%M%S")
    dst = out_dir / f"cassie_{stamp}.db"
    dst_tmp = dst.with_suffix(".db.tmp")
    src = sqlite3.connect(str(db))
    out = sqlite3.connect(str(dst_tmp))
    try:
        src.backup(out)          # 在线备份（WAL 安全）
    finally:
        out.close()              # Windows 下必须显式关闭，否则 replace 报占用
        src.close()
    # 完整性校验（先校验临时文件，再原子改名）
    check = sqlite3.connect(str(dst_tmp))
    try:
        ok = check.execute("PRAGMA integrity_check").fetchone()
    finally:
        check.close()
    if not ok or ok[0] != "ok":
        dst_tmp.unlink(missing_ok=True)
        raise RuntimeError(f"备份完整性校验失败：{ok}")
    dst_tmp.replace(dst)
    # 保留策略
    old = _list(out_dir)[keep:]
    for p in old:
        p.unlink(missing_ok=True)
    return dst


def main() -> int:
    ap = argparse.ArgumentParser(description="CASSIE SQLite 在线备份")
    ap.add_argument("--db", default=str(DEFAULT_DB), help="源数据库路径")
    ap.add_argument("--out", default=str(REPO / "backups"), help="备份目录")
    ap.add_argument("--keep", type=int, default=7, help="保留最近 N 份（默认 7）")
    ap.add_argument("--list", action="store_true", help="只列出已有备份")
    a = ap.parse_args()
    out_dir = Path(a.out)
    if a.list:
        files = _list(out_dir)
        for p in files:
            print(f"{p.name}  {p.stat().st_size / 1024:.0f} KB")
        if not files:
            print("（无备份）")
        return 0
    try:
        dst = backup(Path(a.db), out_dir, a.keep)
    except Exception as exc:  # noqa: BLE001
        print(f"[backup] FAIL {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    print(f"[backup] OK {dst}  {dst.stat().st_size / 1024:.0f} KB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())