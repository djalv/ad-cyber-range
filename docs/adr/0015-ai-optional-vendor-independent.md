# ADR 0015 — Assistência de IA opcional e independente de fornecedor

- **Status:** Aceito
- **Data:** 2026-11-23
- **Decisores:** Mantenedor da plataforma

## Contexto

A instalação deve ser acessível a iniciantes, mas a IA não pode ser requisito nem fonte de verdade sobre segurança.

## Decisão

A **integração com IA é opcional** e independente de fornecedor; a **instalação convencional (CLI/TUI) é obrigatória** (AI-01). O motor determinístico continua responsável por validação, planejamento, execução e liberação. Uma resposta textual da IA não é evidência de que a infraestrutura está segura.

## Consequências

- (+) A plataforma funciona sem IA; superfície de confiança controlada.
- (−) Dupla manutenção (caminho com e sem IA).
