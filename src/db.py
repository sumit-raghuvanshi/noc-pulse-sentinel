import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

IST = timezone(timedelta(hours=5, minutes=30), name="IST")


def now_ist_iso() -> str:
    return datetime.now(IST).isoformat(timespec="seconds")


def get_connection(db_path: str) -> sqlite3.Connection:
    if db_path != ":memory:":
        path = Path(db_path)
        if path.parent and str(path.parent) not in ("", "."):
            path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(path))
    else:
        conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: str) -> sqlite3.Connection:
    conn = get_connection(db_path)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS incidents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            target_name TEXT NOT NULL,
            severity TEXT NOT NULL,
            impact TEXT NOT NULL,
            urgency TEXT NOT NULL,
            runbook_id TEXT NOT NULL,
            reason TEXT NOT NULL,
            runbook TEXT NOT NULL,
            status TEXT NOT NULL,
            resolution_note TEXT,
            opened_at TEXT NOT NULL,
            resolved_at TEXT
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS probe_metrics (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            target_name TEXT NOT NULL,
            checked_at TEXT NOT NULL,
            tcp_ok INTEGER NOT NULL,
            rtt_ms REAL NOT NULL,
            dns_ok INTEGER NOT NULL,
            detail TEXT NOT NULL
        )
        """
    )
    conn.commit()
    return conn


def record_metric(
    conn: sqlite3.Connection,
    target_name: str,
    tcp_ok: bool,
    rtt_ms: float,
    dns_ok: bool,
    detail: str,
) -> None:
    conn.execute(
        """
        INSERT INTO probe_metrics (target_name, checked_at, tcp_ok, rtt_ms, dns_ok, detail)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (target_name, now_ist_iso(), int(tcp_ok), rtt_ms, int(dns_ok), detail),
    )
    conn.commit()
