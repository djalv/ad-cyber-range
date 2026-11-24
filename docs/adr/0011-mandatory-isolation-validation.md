# ADR 0011 — Validação de isolamento obrigatória

- **Status:** Aceito
- **Data:** 2026-11-23
- **Decisores:** Mantenedor da plataforma

## Contexto

Um `ping` ou uma única porta aberta não provam isolamento; a liberação do aluno não pode depender de inspeção informal.

## Decisão

A validação de isolamento (gates **G2a–G2f**) é **obrigatória** e combina inspeção de política, verificação de rotas e tentativas de acesso a **destinos de controle próprios**. UNKNOWN em verificação obrigatória bloqueia, como FAIL.

## Consequências

- (+) Liberação baseada em evidência; testes negativos por fronteira e destino.
- (−) Suíte de contenção e destinos de teste próprios a manter.
