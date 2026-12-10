# Architecture — NOC Pulse Sentinel × SentinelLake

## High-Level Data Flow

```text
Targets (config/targets.json)            Demo Threat Feeds (CSV / JSON)
          |                                           |
          v                                           v
  TCP / DNS Probes (src/probes.py)      Canonical IOC Normalization & Validation
          |                                           |
          v                                    +------+------+
 Flap-Protected Alert Engine (alerter.py)      |             |
   (3 fails -> OPEN, 2 passes -> RESOLVED)     v             v
          |                              Accepted IOCs   Quarantine
          v                                    |
 SQLite Telemetry & Incidents (IST)     PostgreSQL 18 Warehouse / Spark Analytics
          |
   +------+-------------------+
   |                          |
   v                          v
L1 Triage CLI &         ServiceNow JSON Export &
Live Wallboard (IST)    GitHub Pages Live Demo (docs/index.html)
```

## Core NOC Design Decisions
1. **Consecutive-Failure Flap Protection:** Suppresses transient packet loss or jitter by requiring `failure_threshold` (default `3`) failed checks before opening an incident.
2. **Duplicate Suppression:** Maintains at most one `OPEN` incident per configuration item (`target_name`) to prevent alert storms.
3. **IST-First Operations (`Asia/Kolkata`, `UTC+05:30`):** Standardizes all telemetry, incident timestamps, and ServiceNow payloads to Indian Standard Time for India NOC shifts.
4. **Zero External Runtime Dependencies:** Uses Python standard library (`socket`, `sqlite3`, `http.server`, `json`) for reliable execution on Windows and Linux hosts.
