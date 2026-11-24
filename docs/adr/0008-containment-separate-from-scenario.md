# ADR 0008 — Contenção permanente separada do cenário

- **Status:** Aceito
- **Data:** 2026-11-23
- **Decisores:** Mantenedor da plataforma

## Contexto

O gateway de contenção não pode fazer parte do conjunto de alvos, e `adlab reset/destroy` de um cenário não deve recriar/derrubar o firewall externo.

## Decisão

O controlador IaC, o gateway de contenção, os states e os registros de auditoria ficam **fora** das redes vulneráveis. O firewall externo é uma fronteira **permanente e descartável-independente** do run.

## Consequências

- (+) Kill switch sobrevive a falhas do run; desinstalar a plataforma é operação distinta e de maior impacto.
- (−) Exige inventário de propriedade para nunca remover recursos permanentes por prefixo.
