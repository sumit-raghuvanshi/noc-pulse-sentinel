import sqlite3
from dataclasses import dataclass, field
from src.db import now_ist_iso, record_metric
from src.probes import ProbeResult


@dataclass
class StreakState:
    fail_streak: int = 0
    pass_streak: int = 0
    alert_active: bool = False


@dataclass
class AlertEngine:
    failure_threshold: int = 3
    recovery_threshold: int = 2
    states: dict[str, StreakState] = field(default_factory=dict)

    def get_state(self, target_name: str) -> StreakState:
        if target_name not in self.states:
            self.states[target_name] = StreakState()
        return self.states[target_name]

    def process_result(self, conn: sqlite3.Connection, target: dict, result: ProbeResult) -> str:
        name = target["name"]
        state = self.get_state(name)
        record_metric(
            conn=conn,
            target_name=name,
            tcp_ok=result.tcp_ok,
            rtt_ms=result.rtt_ms,
            dns_ok=result.dns_ok,
            detail=result.detail,
        )

        if result.healthy:
            state.pass_streak += 1
            state.fail_streak = 0
            if state.alert_active and state.pass_streak >= self.recovery_threshold:
                state.alert_active = False
                self._resolve_incident(conn, name, "Auto-resolved after consecutive healthy probes.")
                return f"[RESOLVED] {name} recovered ({result.detail})"
            if state.alert_active:
                return f"[RECOVERY {state.pass_streak}/{self.recovery_threshold}] {name} — {result.detail}"
            return f"[OK] {name} — {result.detail}"

        state.fail_streak += 1
        state.pass_streak = 0
        if state.fail_streak >= self.failure_threshold:
            if not state.alert_active:
                state.alert_active = True
                self._open_incident(conn, target, result.detail)
            return f"[INCIDENT OPEN] {name} ({target['severity']}) — {result.detail}"

        return f"[FLAP WATCH {state.fail_streak}/{self.failure_threshold}] {name} — {result.detail}"

    def manual_resolve(
        self,
        conn: sqlite3.Connection,
        target_name: str,
        note: str = "Resolved manually by L1 NOC Engineer.",
    ) -> int:
        state = self.get_state(target_name)
        state.fail_streak = 0
        state.pass_streak = self.recovery_threshold
        state.alert_active = False
        return self._resolve_incident(conn, target_name, note)

    def _open_incident(self, conn: sqlite3.Connection, target: dict, reason: str) -> None:
        existing = conn.execute(
            "SELECT id FROM incidents WHERE target_name = ? AND status = 'OPEN'",
            (target["name"],),
        ).fetchone()
        if existing is None:
            conn.execute(
                """
                INSERT INTO incidents (
                    target_name, severity, impact, urgency, runbook_id,
                    reason, runbook, status, opened_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, 'OPEN', ?)
                """,
                (
                    target["name"],
                    target.get("severity", "P3"),
                    target.get("impact", "Medium"),
                    target.get("urgency", "Medium"),
                    target.get("runbook_id", "RB-GEN-00"),
                    reason,
                    target.get("runbook", "Check host reachability and service logs."),
                    now_ist_iso(),
                ),
            )
            conn.commit()

    def _resolve_incident(self, conn: sqlite3.Connection, target_name: str, note: str) -> int:
        cur = conn.execute(
            """
            UPDATE incidents
            SET status = 'RESOLVED', resolution_note = ?, resolved_at = ?
            WHERE target_name = ? AND status = 'OPEN'
            """,
            (note, now_ist_iso(), target_name),
        )
        conn.commit()
        return cur.rowcount
