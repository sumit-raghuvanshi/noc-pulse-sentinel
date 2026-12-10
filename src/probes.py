import socket
import time
from dataclasses import dataclass
from typing import Optional


@dataclass
class ProbeResult:
    target_name: str
    tcp_ok: bool
    rtt_ms: float
    dns_ok: bool
    detail: str

    @property
    def healthy(self) -> bool:
        return self.tcp_ok and self.dns_ok


def check_tcp_port(host: str, port: int, timeout: float = 2.0) -> tuple[bool, float, str]:
    start = time.perf_counter()
    try:
        with socket.create_connection((host, port), timeout=timeout):
            rtt_ms = round((time.perf_counter() - start) * 1000.0, 2)
            return True, rtt_ms, f"TCP/{port} reachable ({rtt_ms} ms)"
    except OSError as exc:
        rtt_ms = round((time.perf_counter() - start) * 1000.0, 2)
        return False, rtt_ms, f"TCP/{port} failed on {host}: {exc}"


def check_dns_resolution(domain: Optional[str]) -> tuple[bool, str]:
    if not domain:
        return True, "DNS check skipped"
    try:
        resolved_ip = socket.gethostbyname(domain)
        return True, f"DNS {domain} -> {resolved_ip}"
    except socket.gaierror as exc:
        return False, f"DNS lookup failed for {domain}: {exc}"


def run_probe(target: dict, sim_mode: Optional[str] = None) -> ProbeResult:
    name = target["name"]
    host = target["host"]
    port = int(target["tcp_port"])
    domain = target.get("dns_test_domain")

    if sim_mode == "tcp-down":
        return ProbeResult(name, False, -1.0, True, f"Simulated TCP/{port} failure on {host}")
    if sim_mode == "dns-fail":
        return ProbeResult(name, True, 12.4, False, f"Simulated DNS resolution failure for {domain or host}")

    tcp_ok, rtt_ms, tcp_msg = check_tcp_port(host, port)
    dns_ok, dns_msg = check_dns_resolution(domain)

    parts = [tcp_msg]
    if domain:
        parts.append(dns_msg)

    return ProbeResult(
        target_name=name,
        tcp_ok=tcp_ok,
        rtt_ms=rtt_ms,
        dns_ok=dns_ok,
        detail=" | ".join(parts),
    )
