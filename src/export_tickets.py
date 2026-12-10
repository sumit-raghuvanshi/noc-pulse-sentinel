import argparse
import json
from pathlib import Path
from src.db import init_db, now_ist_iso

SEVERITY_MAP = {
    "P1": {"priority": "1 - Critical", "impact": "1 - High", "urgency": "1 - High", "group": "L2 Network Operations"},
    "P2": {"priority": "2 - High", "impact": "2 - Medium", "urgency": "1 - High", "group": "L1 NOC Service Desk"},
    "P3": {"priority": "3 - Moderate", "impact": "3 - Low", "urgency": "2 - Medium", "group": "L1 NOC Service Desk"},
    "P4": {"priority": "4 - Low", "impact": "3 - Low", "urgency": "3 - Low", "group": "L1 NOC Service Desk"},
}


def build_servicenow_payload(row) -> dict:
    sev = SEVERITY_MAP.get(row["severity"], SEVERITY_MAP["P3"])
    state = "6 - Resolved" if row["status"] == "RESOLVED" else "2 - In Progress"
    notes = f"Runbook {row['runbook_id']}: {row['runbook']}"
    if row["resolution_note"]:
        notes += f" | Resolution: {row['resolution_note']}"
    return {
        "external_incident_id": f"NOC-{row['id']:05d}",
        "cmdb_ci": row["target_name"],
        "category": "Network",
        "subcategory": "Connectivity / DNS",
        "state": state,
        "priority": sev["priority"],
        "impact": sev["impact"],
        "urgency": sev["urgency"],
        "assignment_group": sev["group"],
        "short_description": f"[{row['severity']}] {row['target_name']} health check failure",
        "description": row["reason"],
        "work_notes": notes,
        "timezone": "Asia/Kolkata (IST, UTC+05:30)",
        "opened_at_ist": row["opened_at"],
        "resolved_at_ist": row["resolved_at"],
    }


def export_incidents(db_path: str, output_path: str, include_all: bool = False) -> int:
    conn = init_db(db_path)
    try:
        query = (
            "SELECT * FROM incidents ORDER BY id DESC"
            if include_all
            else "SELECT * FROM incidents WHERE status = 'OPEN' ORDER BY id DESC"
        )
        rows = conn.execute(query).fetchall()
        payload = {
            "exported_at_ist": now_ist_iso(),
            "source_system": "noc-pulse-sentinel",
            "ticket_count": len(rows),
            "records": [build_servicenow_payload(r) for r in rows],
        }
    finally:
        conn.close()

    out_file = Path(output_path)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return len(payload["records"])


def main() -> None:
    parser = argparse.ArgumentParser(description="Export NOC incidents to ServiceNow-compatible JSON (IST)")
    parser.add_argument("--config", default="config/targets.json", help="Path to target configuration JSON")
    parser.add_argument("--output", default="exports/servicenow_incidents.json", help="Output JSON file path")
    parser.add_argument("--all", action="store_true", help="Include resolved incidents in export")
    args = parser.parse_args()

    with open(args.config, "r", encoding="utf-8") as handle:
        cfg = json.load(handle)

    count = export_incidents(cfg.get("db_path", "noc_incidents.db"), args.output, include_all=args.all)
    print(f"[EXPORTED] {count} incident(s) written to {args.output}")


if __name__ == "__main__":
    main()
