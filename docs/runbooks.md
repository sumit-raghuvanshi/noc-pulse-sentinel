# L1 NOC Standard Operating Runbooks

## RB-DNS-01 — Primary DNS Resolver Failure (P2)
1. Confirm local interface IP and DNS server settings: `ipconfig /all`.
2. Verify TCP/UDP port 53 reachability: `Test-NetConnection 8.8.8.8 -Port 53`.
3. Test query resolution directly against primary and secondary resolvers: `nslookup example.com 8.8.8.8`.
4. Flush local resolver cache if stale (`ipconfig /flushdns`) and check forwarder latency.
5. If outage persists beyond 10 minutes, escalate to **L2 Network Operations** with `nslookup` and `Test-NetConnection` evidence.

## RB-NET-02 — Edge Gateway / Uplink Unreachable (P1)
1. Check local gateway reachability (`ping <default-gateway>`).
2. Run path diagnostics to identify the failing hop: `tracert 1.1.1.1` or `pathping 1.1.1.1`.
3. Verify whether outage is localized to one subnet or impacts all outbound traffic.
4. Immediately log a `P1 - Critical` ticket and bridge **L2 Network Operations** / ISP Carrier NOC.

## RB-APP-03 — Internal Portal HTTPS / TLS Failure (P3)
1. Check TCP port 443 handshake: `Test-NetConnection 9.9.9.9 -Port 443`.
2. Confirm DNS A-record resolution matches the expected VIP.
3. Inspect service status and latency spikes; attach ServiceNow JSON export (`python -m src.export_tickets --all`) to the ticket.
