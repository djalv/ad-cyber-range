# ADR 0012 — Falha fechada e revogação verificável

- **Status:** Aceito
- **Data:** 2026-11-23
- **Decisores:** Mantenedor da plataforma

## Contexto

Falha de orquestração não pode tornar o laboratório alcançável pela rede real, e a revogação de acesso precisa ser comprovável.

## Decisão

**Fail-closed**: interrupção do controlador, da VPN ou do gateway **mantém** o bloqueio. A revogação de peer/identidade é **verificada** (G2b/N-02): novos fluxos bloqueados, estados encerrados. States sensíveis são cifrados e nunca entram no briefing.

## Consequências

- (+) Kill switch confiável; reabertura exige novo G2.
- (−) Procedimento de emergência precisa funcionar sem depender da CLI, e ser testado em cenário pequeno.
