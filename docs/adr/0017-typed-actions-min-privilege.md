# ADR 0017 — Ações tipadas, privilégio mínimo, aprovação vinculada ao plano

- **Status:** Aceito
- **Data:** 2026-11-23
- **Decisores:** Mantenedor da plataforma

## Contexto

O adaptador de IA não pode oferecer execução de shell arbitrária nem acesso genérico ao sistema de arquivos.

## Decisão

As operações do assistente são **tipadas**, com **privilégio mínimo** e **allowlist** de ações. Mutações exigem **aprovação local** explícita, vinculada a identidade, tipo de ação, `plan_id`, revisão, escopo, prazo e limites de custo. Mudança no plano invalida a aprovação; uma mensagem da IA não vale como confirmação humana.

## Consequências

- (+) Autoridade unidirecional (cliente → MCP → serviço → engine); sem execução de exploração.
- (−) Contrato de operações a versionar e revisar.
