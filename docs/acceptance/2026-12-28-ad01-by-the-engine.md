# AD-01 deployed, opened and destroyed by the engine (days 38 and 40)

**Result: PASS**, except the kill switch, which was not tested. One defect was found and fixed the same day.

**Where:** `pve01`, with the gateway's policy, API user and certificate applied the same day. Two runs of
AD-01, revision 1, variant `hardened`, mode `guided`, one after the other. The student's side was a WireGuard
tunnel in a network namespace of a laptop on the management network, with a key made for the test.

| Check | Observed |
|---|---|
| `adlab deploy AD-01` | READY in 37 min, 27 checks of G0 to G5 in PASS; 16 of them went to `ad_ds` |
| Memory | 8.5 GB reserved; `pve01` kept 2.8 to 3.3 GB available |
| ADMIN_PATH | Opened and closed by the engine; `ADMIN_OPEN` empty once READY |
| `adlab vpn export` | `RUN_ALLOWED` held the run's three networks and nothing else; the state became ACTIVE |
| `adlab reset` | The first run's VMs and secrets were deleted; the second one, READY in 34 min, 28 checks in PASS |
| What the student reaches | `dc01` 389 and 88, `app01` 445 and 80 |
| What the student does not reach (N-01) | `pve01` 8006, the controller 22, the Internet 443, the gateway 443 and 22, all sent into the tunnel on purpose |
| The student's account (ADR-0035) | Logs on, lists the directory, sees the share and is refused the contracts register |
| A run without that account | `adlab vpn export` refuses it, and access stays closed |
| `adlab vpn revoke` with a connection open (N-02) | The open connection died, no port of the lab answered, the peer was gone from WireGuard and `RUN_ALLOWED` was empty |

**Found:** the engine said "not checked" about the disks of the destroyed run. Its permission on `/vms/<id>`
is deleted by Proxmox together with the VM. By hand, `pvesm list` showed that none was left. The engine now
reads the result of each VM's destruction (ADR-0027, update), and the second run ended in "nothing of it is
left", which `qm list` and `pvesm list` confirmed.

**Not covered:** the kill switch (G2e, N-03), which needs the controller stopped, and the `default` variant.
