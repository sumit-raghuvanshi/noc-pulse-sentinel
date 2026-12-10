import json
import tempfile
import unittest
from pathlib import Path
from src.alerter import AlertEngine
from src.db import init_db
from src.export_tickets import export_incidents
from src.probes import ProbeResult


class TestNocPulseSentinel(unittest.TestCase):
    def test_flap_protection_and_auto_recovery(self) -> None:
        conn = init_db(":memory:")
        engine = AlertEngine(failure_threshold=3, recovery_threshold=2)
        target = {
            "name": "corp-dns-primary",
            "host": "8.8.8.8",
            "tcp_port": 53,
            "severity": "P2",
            "impact": "Medium",
            "urgency": "High",
            "runbook_id": "RB-DNS-01",
            "runbook": "Check resolver reachability.",
        }

        bad = ProbeResult("corp-dns-primary", False, -1.0, False, "TCP/53 failed")
        good = ProbeResult("corp-dns-primary", True, 14.2, True, "TCP/53 reachable")

        self.assertIn("[FLAP WATCH 1/3]", engine.process_result(conn, target, bad))
        self.assertIn("[FLAP WATCH 2/3]", engine.process_result(conn, target, bad))
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM incidents WHERE status = 'OPEN'").fetchone()[0], 0)

        self.assertIn("[INCIDENT OPEN]", engine.process_result(conn, target, bad))
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM incidents WHERE status = 'OPEN'").fetchone()[0], 1)

        self.assertIn("[RECOVERY 1/2]", engine.process_result(conn, target, good))
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM incidents WHERE status = 'OPEN'").fetchone()[0], 1)

        self.assertIn("[RESOLVED]", engine.process_result(conn, target, good))
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM incidents WHERE status = 'OPEN'").fetchone()[0], 0)
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM incidents WHERE status = 'RESOLVED'").fetchone()[0], 1)
        conn.close()

    def test_manual_resolve_and_servicenow_export(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_file = Path(tmp_dir) / "test_noc.db"
            out_file = Path(tmp_dir) / "servicenow.json"
            conn = init_db(str(db_file))
            engine = AlertEngine(failure_threshold=2, recovery_threshold=2)
            target = {
                "name": "edge-gateway-check",
                "host": "1.1.1.1",
                "tcp_port": 443,
                "severity": "P1",
                "impact": "High",
                "urgency": "Critical",
                "runbook_id": "RB-NET-02",
                "runbook": "Check default gateway and tracert.",
            }
            bad = ProbeResult("edge-gateway-check", False, -1.0, True, "TCP/443 timeout")
            engine.process_result(conn, target, bad)
            engine.process_result(conn, target, bad)

            updated = engine.manual_resolve(conn, "edge-gateway-check", "ISP failover verified.")
            self.assertEqual(updated, 1)
            conn.close()

            count = export_incidents(str(db_file), str(out_file), include_all=True)
            self.assertEqual(count, 1)
            data = json.loads(out_file.read_text(encoding="utf-8"))
            self.assertEqual(data["records"][0]["state"], "6 - Resolved")
            self.assertIn("+05:30", data["records"][0]["opened_at_ist"])


if __name__ == "__main__":
    unittest.main()
