# Referências técnicas

Pontos de partida para a implementação. As versões, preços e regras de licenciamento devem ser
**reconfirmados no momento da implantação**. O catálogo e as interfaces descritos neste projeto
são propostas próprias; não são funcionalidades atribuídas aos projetos citados.

## Provisionamento e configuração
- [1] Terraform Provider for Proxmox VE — bpg/proxmox — <https://registry.terraform.io/providers/bpg/proxmox/latest/docs>
- [2] Ansible — coleção `microsoft.ad` — <https://docs.ansible.com/ansible/latest/collections/microsoft/ad/index.html>
- [3] Ansible — coleção `ansible.windows` — <https://docs.ansible.com/ansible/latest/collections/ansible/windows/index.html>
- [29] Ansible Runner — <https://ansible.readthedocs.io/projects/runner/>

## Inspiração de arquitetura
- [4] Orange Cyberdefense — Game of Active Directory (GOAD) — <https://github.com/Orange-Cyberdefense/GOAD>
- [5] Ludus — documentação — <https://docs.ludus.cloud/docs/intro/>
- [9] Ludus — integração com GOAD — <https://docs.ludus.cloud/docs/environment-guides/goad/>

## Plataforma e segurança de AD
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

## VPN e firewall
- [18][20] WireGuard — Quick Start — <https://www.wireguard.com/quickstart/>
- [19] OPNsense — Documentation — <https://docs.opnsense.org/>
- [21] Tailscale — Subnet routers — <https://tailscale.com/docs/features/subnet-routers>
- [22] Tailscale — Grants — <https://tailscale.com/docs/features/access-control/grants/grants-explained>
- [23] OPNsense — API Reference — <https://docs.opnsense.org/development/api.html>
- [24] OPNsense — Firewall API — <https://docs.opnsense.org/development/api/core/firewall.html>
- [25] O-X-L — OPNsense Ansible Collection (community) — <https://ansible-opnsense.oxl.app/>
- [28] Headscale — <https://headscale.net/>

## CLI / TUI / modelos
- [30] Typer — <https://typer.tiangolo.com/>
- [31] Textual — <https://textual.textualize.io/>
- [32] Pydantic — <https://docs.pydantic.dev/>

## Assistente (MCP)
- [36] Model Context Protocol — <https://modelcontextprotocol.io/>
- [37] OWASP — MCP Security Cheat Sheet — <https://cheatsheetseries.owasp.org/cheatsheets/MCP_Security_Cheat_Sheet.html>

> Reutilizar componentes de terceiros exige revisão das respectivas **licenças**.
