# ADR 0010 — Interface declarativa não interativa

- **Status:** Aceito
- **Data:** 2026-11-23
- **Decisores:** Mantenedor da plataforma

## Contexto

Pipelines de CI e automação precisam de execução reprodutível com saída estruturada e códigos de saída estáveis.

## Decisão

A CLI aceita um **arquivo de configuração** em execução não interativa, com saída estruturada para CI. Um modo de **aprovação explícita de plano** é oferecido, mas **não** equivale a desligar o preflight.

## Consequências

- (+) Automação reprodutível; separação entre escolha de infraestrutura e execução.
- (−) Dois caminhos (interativo/declarativo) a manter em paridade.
