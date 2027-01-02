# Technical references

Starting points for the implementation. Versions, prices, licensing terms and usage policies
must be **checked again at implementation time**. The catalog and the interfaces described in
this project are its own proposals, not features of the projects cited here.

## Provisioning and configuration
- [1] Terraform Provider for Proxmox VE — bpg/proxmox — <https://registry.terraform.io/providers/bpg/proxmox/latest/docs>
- [2] Ansible — `microsoft.ad` collection — <https://docs.ansible.com/ansible/latest/collections/microsoft/ad/index.html>
- [3] Ansible — `ansible.windows` collection — <https://docs.ansible.com/ansible/latest/collections/ansible/windows/index.html>
- [29] Ansible Runner — <https://ansible.readthedocs.io/projects/runner/>
- [47] WinSW — the wrapper of AD-07's services, MIT license — <https://github.com/winsw/winsw>

## Architectural inspiration
- [4] Orange Cyberdefense — Game of Active Directory (GOAD) — <https://github.com/Orange-Cyberdefense/GOAD>
- [5] Ludus — documentation — <https://docs.ludus.cloud/docs/intro/>
- [9] Ludus — GOAD integration — <https://docs.ludus.cloud/docs/environment-guides/goad/>

## Platform and Active Directory security
- [6] Proxmox — Cluster Manager — <https://github.com/proxmox/pve-docs/blob/master/pvecm.adoc>
- [7] Microsoft Learn — Best practices for securing Active Directory — <https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/plan/security-best-practices/best-practices-for-securing-active-directory>
- [8] MITRE ATT&CK — Active Directory Configuration (M1015) — <https://attack.mitre.org/mitigations/M1015>
- [17] Proxmox VE — Administration Guide — <https://pve.proxmox.com/pve-docs/>

## AWS
- [10] Amazon VPC — Subnets — <https://docs.aws.amazon.com/vpc/latest/userguide/configure-subnets.html>
- [11] Amazon VPC — Infrastructure security — <https://docs.aws.amazon.com/vpc/latest/userguide/infrastructure-security.html>
- [12] AWS Client VPN — How it works — <https://docs.aws.amazon.com/vpn/latest/clientvpn-admin/how-it-works.html>
- [13] Amazon EC2 — Instance Metadata Service options — <https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/configuring-instance-metadata-options.html>
- [16] AWS — Penetration Testing Policy — <https://aws.amazon.com/security/penetration-testing/>

## VPN and firewall
- [18][20] WireGuard — Quick Start — <https://www.wireguard.com/quickstart/>
- [19] OPNsense — Documentation — <https://docs.opnsense.org/>
- [21] Tailscale — Subnet routers — <https://tailscale.com/docs/features/subnet-routers>
- [22] Tailscale — Grants — <https://tailscale.com/docs/features/access-control/grants/grants-explained>
- [23] OPNsense — API reference — <https://docs.opnsense.org/development/api.html>
- [24] OPNsense — Firewall API — <https://docs.opnsense.org/development/api/core/firewall.html>
- [25] O-X-L — OPNsense Ansible collection (community) — <https://ansible-opnsense.oxl.app/>
- [28] Headscale — <https://headscale.net/>

## CLI, TUI and models
- [30] Typer — <https://typer.tiangolo.com/>
- [31] Textual — <https://textual.textualize.io/>
- [32] Pydantic — <https://docs.pydantic.dev/>

## Assistant (MCP)
- [36] Model Context Protocol — <https://modelcontextprotocol.io/>
- MCP Python SDK — <https://github.com/modelcontextprotocol/python-sdk>
- [37] OWASP — MCP Security Cheat Sheet — <https://cheatsheetseries.owasp.org/cheatsheets/MCP_Security_Cheat_Sheet.html>

## CRTE track, cloud and hybrid identity
- [39] Amazon EC2 — Spot prices — <https://aws.amazon.com/ec2/spot/pricing/>
- [40] Amazon EC2 — Spot interruptions — <https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/interruption-behavior.html>
- [41] AWS — Windows licensing — <https://aws.amazon.com/windows/faq/>
- [42] Microsoft Entra Connect — prerequisites — <https://learn.microsoft.com/en-us/entra/identity/hybrid/connect/how-to-connect-install-prerequisites>
- [43] Microsoft Entra ID Free — <https://learn.microsoft.com/en-us/azure/cost-management-billing/manage/microsoft-entra-id-free>
- [44] Microsoft — Penetration testing rules of engagement — <https://www.microsoft.com/en-us/msrc/pentest-rules-of-engagement>
- [45] Microsoft Defender for Cloud — prices — <https://azure.microsoft.com/en-us/pricing/details/defender-for-cloud/>
- [46] Privileged Access Management for AD DS — <https://learn.microsoft.com/en-us/microsoft-identity-manager/pam/privileged-identity-management-for-active-directory-domain-services>

> Reusing third-party components requires reviewing their **licenses**.
