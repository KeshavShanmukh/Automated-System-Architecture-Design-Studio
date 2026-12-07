#!/usr/bin/env python3
"""Database backup and verification script for SQLite and PostgreSQL."""

from __future__ import annotations

import argparse
import hashlib
import shutil
import sqlite3
import subprocess
from datetime import datetime, timezone
from pathlib import Path


def backup_sqlite(db_path: Path, out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    dest = out_dir / f"asads_sqlite_backup_{ts}.db"
    src_conn = sqlite3.connect(str(db_path))
    dst_conn = sqlite3.connect(str(dest))
    with dst_conn:
        src_conn.backup(dst_conn)
    dst_conn.close()
    src_conn.close()

    digest = hashlib.sha256(dest.read_bytes()).hexdigest()
    (dest.with_suffix(".db.sha256")).write_text(f"{digest}  {dest.name}\n", encoding="utf-8")
    return dest


def backup_postgres(pg_url: str, out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    dest = out_dir / f"asads_pg_backup_{ts}.dump"
    pg_dump = shutil.which("pg_dump")
    if not pg_dump:
        raise RuntimeError("pg_dump executable not found in PATH.")
    subprocess.run([pg_dump, "--format=custom", f"--file={dest}", pg_url], check=True)
    return dest


def main() -> None:
    parser = argparse.ArgumentParser(description="ASADS Database Backup Utility")
    parser.add_argument("--sqlite-path", type=Path, default=Path("backend/asads_dev.db"))
    parser.add_argument("--pg-url", type=str, default="")
    parser.add_argument("--out-dir", type=Path, default=Path("backups"))
    args = parser.parse_args()

    if args.pg_url:
        out = backup_postgres(args.pg_url, args.out_dir)
    else:
        out = backup_sqlite(args.sqlite_path, args.out_dir)
    print(f"Backup created successfully: {out}")


if __name__ == "__main__":
    main()
