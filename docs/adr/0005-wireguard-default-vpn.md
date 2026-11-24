# ADR 0005 — WireGuard como VPN padrão

- **Status:** Aceito
- **Data:** 2026-11-23
- **Decisores:** Mantenedor da plataforma

## Contexto

O acesso do aluno precisa de um canal autenticado que opere de forma independente de um serviço de coordenação de terceiros, inclusive atrás de rede residencial.

## Decisão

**WireGuard (P0)** é a VPN padrão: autentica pares por chave e transporta pacotes cifrados. `AllowedIPs` é restrito aos CIDRs do run, **não** é rota padrão e **não** substitui o firewall stateful.

## Consequências

- (+) Operação independente, simples e auditável; identidade por par vinculada ao `run_id`.
- (−) NAT traversal e endpoint alcançável precisam ser tratados (preflight valida o endpoint UDP).
