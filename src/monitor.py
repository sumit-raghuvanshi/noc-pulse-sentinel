import argparse
import json
import time
from src.alerter import AlertEngine
from src.db import init_db
from src.probes import run_probe


def load_config(config_path: str) -> dict:
    with open(config_path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def main() -> None:
    parser = argparse.ArgumentParser(description="NOC Pulse Sentinel Health & Incident Monitor (IST)")
    parser.add_argument("--config", default="config/targets.json", help="Path to target configuration JSON")
    parser.add_argument("--cycles", type=int, default=0, help="Number of poll cycles (0 = run continuously)")
    parser.add_argument(
        "--simulate",
        choices=["tcp-down", "dns-fail"],
        default=None,
        help="Simulate a fault condition for NOC triage testing",
    )
    args = parser.parse_args()

    cfg = load_config(args.config)
    conn = init_db(cfg.get("db_path", "noc_incidents.db"))
    engine = AlertEngine(
        failure_threshold=int(cfg.get("failure_threshold", 3)),
        recovery_threshold=int(cfg.get("recovery_threshold", 2)),
    )
    interval = int(cfg.get("poll_interval_sec", 15))
    completed = 0

    try:
        while True:
            for target in cfg["targets"]:
                result = run_probe(target, sim_mode=args.simulate)
                line = engine.process_result(conn, target, result)
                print(line)
            completed += 1
            if args.cycles > 0 and completed >= args.cycles:
                break
            time.sleep(interval)
    except KeyboardInterrupt:
        print("\n[STOPPED] Monitor shut down cleanly.")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
