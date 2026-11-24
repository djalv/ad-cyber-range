# ADR 0006 — Tailscale e Headscale como backends opcionais

- **Status:** Aceito
- **Data:** 2026-11-23
- **Decisores:** Mantenedor da plataforma

## Contexto

Algumas instalações preferem malha gerenciada; não devemos acoplar o P0 a elas.

## Decisão

**Tailscale (P1)** e **Headscale (P2)** são backends opcionais de acesso, em fases posteriores, sujeitos à mesma homologação (roteamento, autenticação, revogação, indisponibilidade do servidor de controle). Não substituem transparentemente o WireGuard.

## Consequências

- (+) Flexibilidade de conectividade (subnet routers, grants/ACL).
- (−) Dependência de serviço de coordenação/relays; exige validação de SNAT e de ocultação de origem.
