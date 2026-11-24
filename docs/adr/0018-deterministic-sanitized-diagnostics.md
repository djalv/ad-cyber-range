# ADR 0018 — Diagnósticos determinísticos e sanitizados

- **Status:** Aceito
- **Data:** 2026-11-23
- **Decisores:** Mantenedor da plataforma

## Contexto

Logs, nomes de recursos e mensagens de terceiros devem ser tratados como dados não confiáveis, e o modo Blind/Exam não pode vazar o gabarito pela IA.

## Decisão

Diagnósticos entregues à IA são **determinísticos** e **sanitizados** no controlador: sem senhas, chaves, arquivos de state, configurações VPN completas ou dumps de log. O MCP aplica schemas fechados, limites de tamanho e allowlists; não aceita caminhos arbitrários nem URLs externas. Em Blind/Exam, manifesto privado, seed reveladora e gabarito **não** são expostos (AI-05/AI-06).

## Consequências

- (+) Reduz superfície de injeção por prompt; preserva a integridade pedagógica.
- (−) Camada de sanitização a manter e testar (AI-04…AI-06).
