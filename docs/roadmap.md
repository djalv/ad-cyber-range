# Roadmap

A implementação segue entregas incrementais que validam as premissas de arquitetura **antes** de
ampliar o catálogo. A primeira meta não é ter 32 ambientes; é comprovar que um ambiente simples
consegue ser **criado, validado, usado e removido com segurança**. A partir daí, novas famílias
aproveitam os módulos já testados.

| Marco | Entrega e condição de avanço | Estado |
|---|---|---|
| **M0 — Fundação** | Schemas, `adlab init/doctor/plan`, laboratório piloto e matriz de versões | 🟡 em andamento |
| **M1 — MVP** | Proxmox standalone, OPNsense + WireGuard; **AD-01** e **AD-03** com deploy/reset/destroy aprovados e gates G2a–f | ⬜ |
| **M2 — Serviços** | AD-06, AD-09, AD-14; papéis reutilizáveis (identidade, arquivos, aplicações) | ⬜ |
| **M3 — Identidade avançada** | AD-17, AD-24: PKI/AD CS e múltiplos domínios; testes intersite | ⬜ |
| **M4 — Observabilidade** | AD-30: logs, avaliação e repetição defensiva (Purple Team) | ⬜ |
| **M5 — Catálogo** | 24 famílias restantes, publicadas por lotes com piloto humano | ⬜ |
| **M6 — Otimização** | Blue-green, scheduler, quotas, snapshots coordenados, métricas | ⬜ |

## Portabilidade (paralela ao catálogo)

| Marco | Entrega |
|---|---|
| M1 (MVP) | Proxmox standalone, OPNsense, WireGuard; instalação/reset/destroy aprovados |
| M2 | Cluster único multi-nó e múltiplos clusters; placement, rotas intersite |
| M3 | Backend AWS EC2: VPC privada, imagens, IAM, custos/TTL e dois cenários piloto |
| M4 | Tailscale, depois Headscale; compatibilidade, revogação, isolamento e falha testados |

## Integração com IA (opcional, após M1)

| Incremento | Entrega |
|---|---|
| M1-A | MCP local **somente leitura** (diagnóstico/planejamento) |
| M1-B | Solicitações de operações com **aprovação local** explícita |
| Posterior | Plugin remoto, sujeito a revisão de segurança; não condiciona a publicação self-hosted |

## Decisões a registrar

Toda decisão arquitetural vira um [ADR](./adr/) curto: provider, estratégia de state, rede entre
clusters, padrão de templates, modelo de segredos, acesso do aluno, estratégia de reset e
critérios de aceitação. As decisões podem ser revistas quando houver medições de capacidade ou
problemas de compatibilidade, sem alterar retroativamente o significado das versões anteriores.
