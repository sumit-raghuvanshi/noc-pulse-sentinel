import argparse
import html
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from src.db import init_db, now_ist_iso


def fetch_dashboard_data(db_path: str) -> dict:
    conn = init_db(db_path)
    try:
        latest_probes = conn.execute(
            """
            SELECT p.target_name, p.checked_at, p.tcp_ok, p.rtt_ms, p.dns_ok, p.detail
            FROM probe_metrics p
            INNER JOIN (
                SELECT target_name, MAX(id) AS max_id
                FROM probe_metrics
                GROUP BY target_name
            ) latest ON p.id = latest.max_id
            ORDER BY p.target_name ASC
            """
        ).fetchall()

        incidents = conn.execute(
            """
            SELECT id, target_name, severity, runbook_id, reason, runbook, status, resolution_note, opened_at, resolved_at
            FROM incidents
            ORDER BY CASE WHEN status = 'OPEN' THEN 0 ELSE 1 END, id DESC
            LIMIT 25
            """
        ).fetchall()

        return {
            "generated_at_ist": now_ist_iso(),
            "probes": [dict(r) for r in latest_probes],
            "incidents": [dict(r) for r in incidents],
        }
    finally:
        conn.close()


def render_html(data: dict) -> str:
    probes = data["probes"]
    incidents = data["incidents"]
    open_count = sum(1 for i in incidents if i["status"] == "OPEN")
    healthy_count = sum(1 for p in probes if p["tcp_ok"] and p["dns_ok"])

    probe_rows = ""
    for p in probes:
        is_up = bool(p["tcp_ok"] and p["dns_ok"])
        badge = '<span class="badge ok">UP</span>' if is_up else '<span class="badge down">DOWN</span>'
        rtt = f"{p['rtt_ms']} ms" if p["rtt_ms"] >= 0 else "N/A"
        probe_rows += f"""
        <tr>
          <td><strong>{html.escape(p['target_name'])}</strong></td>
          <td>{badge}</td>
          <td>{rtt}</td>
          <td>{html.escape(p['detail'])}</td>
          <td>{html.escape(p['checked_at'])}</td>
        </tr>
        """

    if not probe_rows:
        probe_rows = '<tr><td colspan="5" class="muted">No probe telemetry recorded yet. Run python -m src.monitor first.</td></tr>'

    incident_rows = ""
    for inc in incidents:
        sev_cls = inc["severity"].lower()
        st_cls = "down" if inc["status"] == "OPEN" else "ok"
        incident_rows += f"""
        <tr>
          <td>NOC-{inc['id']:05d}</td>
          <td><span class="badge {st_cls}">{html.escape(inc['status'])}</span></td>
          <td><span class="badge {sev_cls}">{html.escape(inc['severity'])}</span></td>
          <td><strong>{html.escape(inc['target_name'])}</strong></td>
          <td>{html.escape(inc['reason'])}</td>
          <td><strong>{html.escape(inc['runbook_id'])}</strong>: {html.escape(inc['runbook'])}</td>
        </tr>
        """

    if not incident_rows:
        incident_rows = '<tr><td colspan="6" class="muted">No incidents logged.</td></tr>'

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta http-equiv="refresh" content="10" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>NOC Pulse Sentinel — Live Wallboard (IST)</title>
  <style>
    body {{ font-family: Segoe UI, system-ui, sans-serif; background: #0d1117; color: #e6edf3; margin: 0; padding: 24px; }}
    h1 {{ margin: 0 0 8px; font-size: 1.5rem; }}
    .sub {{ color: #8b949e; margin-bottom: 20px; font-size: 0.9rem; }}
    .cards {{ display: flex; gap: 16px; flex-wrap: wrap; margin-bottom: 24px; }}
    .card {{ background: #161b22; border: 1px solid #30363d; border-radius: 8px; padding: 14px 20px; min-width: 170px; }}
    .card .label {{ color: #8b949e; font-size: 0.8rem; text-transform: uppercase; }}
    .card .val {{ font-size: 1.6rem; font-weight: 700; margin-top: 4px; }}
    h2 {{ font-size: 1.1rem; margin: 24px 0 10px; }}
    table {{ width: 100%; border-collapse: collapse; background: #161b22; border: 1px solid #30363d; border-radius: 8px; overflow: hidden; }}
    th, td {{ text-align: left; padding: 10px 12px; border-bottom: 1px solid #21262d; font-size: 0.88rem; vertical-align: top; }}
    th {{ background: #1c2128; color: #8b949e; font-weight: 600; }}
    .badge {{ padding: 2px 8px; border-radius: 999px; font-size: 0.75rem; font-weight: 700; display: inline-block; }}
    .ok {{ background: #1f4d2e; color: #56d364; }}
    .down, .p1 {{ background: #5a1e22; color: #ff7b72; }}
    .p2 {{ background: #5a3a18; color: #ffa657; }}
    .p3, .p4 {{ background: #1d3557; color: #79c0ff; }}
    .muted {{ color: #8b949e; text-align: center; padding: 18px; }}
  </style>
</head>
<body>
  <h1>NOC Pulse Sentinel — Live Operations Wallboard (IST)</h1>
  <div class="sub">Snapshot: {html.escape(data['generated_at_ist'])} &bull; Auto-refreshes every 10s &bull; JSON API: <a href="/api/status" style="color:#58a6ff;">/api/status</a></div>

  <div class="cards">
    <div class="card"><div class="label">Monitored Endpoints</div><div class="val">{len(probes)}</div></div>
    <div class="card"><div class="label">Healthy Now</div><div class="val" style="color:#56d364;">{healthy_count}</div></div>
    <div class="card"><div class="label">Open Incidents</div><div class="val" style="color:{'#ff7b72' if open_count else '#56d364'};">{open_count}</div></div>
  </div>

  <h2>Endpoint Health (Latest Probe)</h2>
  <table>
    <thead><tr><th>Target</th><th>State</th><th>RTT</th><th>Probe Detail</th><th>Checked (IST)</th></tr></thead>
    <tbody>{probe_rows}</tbody>
  </table>

  <h2>Incident Queue &amp; L1 Runbooks</h2>
  <table>
    <thead><tr><th>Ticket</th><th>Status</th><th>Sev</th><th>CI / Target</th><th>Failure Reason</th><th>Runbook Guidance</th></tr></thead>
    <tbody>{incident_rows}</tbody>
  </table>
</body>
</html>"""


def make_handler(db_path: str):
    class DashboardHandler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            data = fetch_dashboard_data(db_path)
            if self.path == "/api/status":
                body = json.dumps(data, indent=2).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return

            body = render_html(data).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args) -> None:
            return

    return DashboardHandler


def main() -> None:
    parser = argparse.ArgumentParser(description="Run local NOC Pulse Sentinel web dashboard (IST)")
    parser.add_argument("--config", default="config/targets.json", help="Path to target configuration JSON")
    parser.add_argument("--host", default="127.0.0.1", help="Bind host")
    parser.add_argument("--port", type=int, default=8080, help="Bind port")
    args = parser.parse_args()

    with open(args.config, "r", encoding="utf-8") as handle:
        cfg = json.load(handle)

    db_path = cfg.get("db_path", "noc_incidents.db")
    server = ThreadingHTTPServer((args.host, args.port), make_handler(db_path))
    print(f"[DASHBOARD] Serving NOC Wallboard at http://{args.host}:{args.port} (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[STOPPED] Dashboard shut down cleanly.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
