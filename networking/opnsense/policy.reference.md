# OPNsense reference policy (ACTIVE state)

| Source → destination | Policy |
|---|---|
| Student VPN → run networks | Allow only the CIDRs and services in the run's scope |
| Run → student VPN / personal LAN | Deny new connections; allow only stateful return traffic |
| Run → Internet / other runs / management | **Deny** by default, IPv6 included |
| Run → internal DNS/NTP | Allow only the approved resolvers and time sources |
| Control plane → run | Deny, or limit to the flows strictly needed after bootstrap |
| Run → external collector | Authenticated ingestion only; no reverse console |

**Kill switch:** losing the controller or the tunnel keeps everything blocked. Reopening access
requires passing gate G2 again. See [`docs/acceptance-gates.md`](../../docs/acceptance-gates.md).
