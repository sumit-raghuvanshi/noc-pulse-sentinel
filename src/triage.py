import argparse
import json
from typing import Optional
from src.db import init_db, now_ist_iso


def print_triage_report(db_path: str, show_all: bool = False) -> None:
    conn = init_db(db_path)
    try:
        query = (
            "SELECT * FROM incidents ORDER BY id DESC"
            if show_all
            else "SELECT * FROM incidents WHERE status = 'OPEN' ORDER BY id DESC"
        )
        rows = conn.execute(query).fetchall()
        if not rows:
            print("No matching incidents found.")
            return

        for row in rows:
            print(
                f"[{row['status']}] NOC-{row['id']:05d} | {row['target_name']} | "
                f"Sev: {row['severity']} (Impact: {row['impact']}, Urgency: {row['urgency']})"
            )
            print(f"  Reason      : {row['reason']}")
            print(f"  Runbook     : [{row['runbook_id']}] {row['runbook']}")
            if row["resolution_note"]:
                print(f"  Resolution  : {row['resolution_note']}")
            print(f"  Opened (IST): {row['opened_at']} | Resolved (IST): {row['resolved_at'] or 'N/A'}")
            print("-" * 76)
    finally:
        conn.close()


def resolve_incidents_cli(
    db_path: str,
    ticket_id: Optional[int] = None,
    resolve_all: bool = False,
    note: str = "Resolved via L1 CLI.",
) -> int:
    conn = init_db(db_path)
    try:
        now = now_ist_iso()
        if resolve_all:
            cur = conn.execute(
                "UPDATE incidents SET status = 'RESOLVED', resolution_note = ?, resolved_at = ? WHERE status = 'OPEN'",
                (note, now),
            )
        elif ticket_id is not None:
            cur = conn.execute(
                "UPDATE incidents SET status = 'RESOLVED', resolution_note = ?, resolved_at = ? WHERE id = ? AND status = 'OPEN'",
                (note, now, ticket_id),
            )
        else:
            return 0
        conn.commit()
        return cur.rowcount
    finally:
        conn.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="NOC Incident Triage & Runbook Viewer (IST)")
    parser.add_argument("--config", default="config/targets.json", help="Path to target configuration JSON")
    parser.add_argument("--all", action="store_true", help="Include resolved incidents")
    parser.add_argument("--resolve-id", type=int, default=None, help="Manually resolve a specific incident ID")
    parser.add_argument("--resolve-all", action="store_true", help="Resolve all open incidents")
    parser.add_argument("--note", default="Resolved manually by L1 NOC Engineer.", help="Resolution note")
    args = parser.parse_args()

    with open(args.config, "r", encoding="utf-8") as handle:
        cfg = json.load(handle)

    db_path = cfg.get("db_path", "noc_incidents.db")
    if args.resolve_all or args.resolve_id is not None:
        updated = resolve_incidents_cli(db_path, ticket_id=args.resolve_id, resolve_all=args.resolve_all, note=args.note)
        print(f"[RESOLVED] Updated {updated} incident(s) at {now_ist_iso()}.")

    print_triage_report(db_path, show_all=args.all)


if __name__ == "__main__":
    main()
