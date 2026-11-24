# ADR 0003 — Packer para imagens-base

- **Status:** Aceito
- **Data:** 2026-11-23
- **Decisores:** Mantenedor da plataforma

## Contexto

Templates de Windows/Linux devem ser versionados, generalizados e preparados para bootstrap, a partir de mídia obtida legalmente.

## Decisão

Usar **Packer** para imagens-base. Cada template aprovado recebe um **identificador imutável**; atualizar uma imagem gera nova revisão, nunca substituição silenciosa. O projeto não redistribui ISOs/chaves.

## Consequências

- (+) Base funcional e endurecida; diferenças pedagógicas pertencem ao papel do cenário.
- (−) O operador fornece mídia/licenças válidas; versões de plugins fixadas antes de publicar o instalador.
