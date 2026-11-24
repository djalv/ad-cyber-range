# ADR 0013 — Cenários descartáveis

- **Status:** Aceito
- **Data:** 2026-11-23
- **Decisores:** Mantenedor da plataforma

## Contexto

Alterações feitas durante o exercício não devem permanecer; a reconstrução deve partir de imagens confiáveis, não de máquinas comprometidas.

## Decisão

Cada exercício é uma **instância descartável**. Na primeira versão, `reset` recria as máquinas a partir das imagens aprovadas e reaplica a configuração lógica; restauração por snapshot é otimização posterior. Não se presume que reverter um DC isolado equivale a restaurar a instância.

## Consequências

- (+) Reprodutibilidade e higiene entre execuções.
- (−) Custo de recriação; blue-green muda a premissa de espaço (duas instâncias coexistem).
