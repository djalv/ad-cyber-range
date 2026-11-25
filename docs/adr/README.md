# Architecture Decision Records (ADRs)

Cada decisão arquitetural é registrada como um ADR curto com **contexto, alternativas,
justificativa, consequências e status**. A aceitação de um ADR **não** significa que o componente
já esteja implementado — significa que a direção está decidida. Decisões podem ser revistas sem
alterar retroativamente o significado das versões anteriores.

Formato: inspirado em [MADR](https://adr.github.io/madr/). Para um novo ADR, copie
[`0000-template.md`](./0000-template.md) e use o próximo número.

## Índice

| # | Decisão | Status |
|---|---|---|
| [0001](./0001-terraform-for-resources.md) | Terraform para recursos de infraestrutura | Aceito |
| [0002](./0002-ansible-for-configuration.md) | Ansible para configuração de sistemas | Aceito |
| [0003](./0003-packer-for-images.md) | Packer para imagens-base | Aceito |
| [0004](./0004-proxmox-first-aws-second.md) | Proxmox como primeiro backend; AWS EC2 como segundo | Aceito |
| [0005](./0005-wireguard-default-vpn.md) | WireGuard como VPN padrão | Aceito |
| [0006](./0006-tailscale-headscale-optional.md) | Tailscale e Headscale como backends opcionais | Aceito |
| [0007](./0007-opnsense-dedicated-firewall.md) | OPNsense dedicado on-premises | Aceito |
| [0008](./0008-containment-separate-from-scenario.md) | Contenção permanente separada do cenário | Aceito |
| [0009](./0009-python-cli-tui-installer.md) | Instalador Python com CLI/TUI | Aceito |
| [0010](./0010-declarative-non-interactive-interface.md) | Interface declarativa não interativa | Aceito |
| [0011](./0011-mandatory-isolation-validation.md) | Validação de isolamento obrigatória | Aceito |
| [0012](./0012-fail-closed-verifiable-revocation.md) | Falha fechada e revogação verificável | Aceito |
| [0013](./0013-disposable-scenarios.md) | Cenários descartáveis | Aceito |
| [0014](./0014-curriculum-independent-of-provider.md) | Contrato curricular independente do provider | Aceito |
| [0015](./0015-ai-optional-vendor-independent.md) | Assistência de IA opcional e independente de fornecedor | Aceito |
| [0016](./0016-local-mcp-first.md) | MCP local como primeira integração | Aceito |
| [0017](./0017-typed-actions-min-privilege.md) | Ações tipadas, privilégio mínimo, aprovação vinculada ao plano | Aceito |
| [0018](./0018-deterministic-sanitized-diagnostics.md) | Diagnósticos determinísticos e sanitizados | Aceito |
| 0019 | Perfil Basic (host de 16 GB) | Reservado (dia 1 do plano) |
| 0020 | Plano de endereçamento do laboratório | Reservado (dia 6 do plano) |
| [0021](./0021-engagement-mode-realistic-evidence.md) | Modo Engajamento: objetivos e evidências realistas em vez de flags | Aceito |
| [0022](./0022-post-engagement-ai-reviewer.md) | Avaliador de IA pós-engajamento (revisão assistida) | Aceito |
