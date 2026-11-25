# ADR 0022 — Avaliador de IA pós-engajamento (revisão assistida)

- **Status:** Aceito
- **Data:** 2026-11-24
- **Decisores:** Mantenedor da plataforma

## Contexto

A especificação prevê IA para instalação, diagnóstico e operação (cap. 14), não para avaliação.
Ela também afirma que a qualidade do raciocínio, a avaliação de impacto e a clareza do relatório
exigem revisão humana ou rubrica criteriosa (§8.2), e a ADR-0018 proíbe expor manifesto privado,
seed ou gabarito nos modos Blind e Exam. No autoestudo, raramente há uma pessoa disponível para
revisar o relatório.

## Alternativas consideradas

- **Só revisão humana (pares).** A mais confiável, mas nem sempre disponível; continua
  recomendada quando houver.
- **IA durante o exercício.** Rejeitada: com acesso ao gabarito, vira fonte de dicas.
- **IA como nota final.** Rejeitada: modelos variam entre execuções, tendem a premiar texto
  confiante e podem ser manipulados pelo conteúdo do relatório.
- **IA pós-engajamento como segunda opinião, com os fatos do engine prevalecendo (escolhida).**

## Decisão

1. **Quando.** `adlab review <run>` só existe com o run em `FINISHED`, `REMEDIATING` ou
   `DESTROYED`. O engine recusa a operação em qualquer outro estado.
2. **Quem.** Uma identidade de revisor separada; não é o assistente MCP usado pelo aluno.
3. **Entradas.** Relatório sanitizado, rubrica ancorada, manifesto do instrutor e `facts.json`
   (ADR-0021). Nada de segredos, state ou logs brutos.
4. **O que julga.** Só o que a máquina não mede: coerência do raciocínio, se a evidência sustenta
   a conclusão, impacto ligado ao negócio, viabilidade da correção e clareza.
5. **Precedência dos fatos.** Os pontos de base objetiva são limitados pelos fatos: sem
   identificador válido, a IA não concede Objetivos. A IA não altera gates nem severidades.
6. **Saída.** `runs/<id>/review.json` em schema fechado: nota por dimensão, justificativa com
   trechos citados do relatório, sugestões, confiança e o modelo/versão usados. A nota é
   consultiva; a decisão final é humana.
7. **Rubrica ancorada.** Cada dimensão descreve o que vale zero, parcial e total.
8. **Debrief simulado.** Opcional: a IA faz o papel do executivo do cliente fictício por
   15 minutos com base no relatório e nos fatos; a transcrição é salva no run.
9. **Segurança.** O relatório é dado não confiável: schema de saída fechado, limite de tamanho,
   sem ferramentas nem rede para o lab. Uso de modelo hospedado exige aviso ao usuário (§14.7).
10. **Calibração.** Antes de confiar nas notas: corrigir à mão ao menos 3 relatórios e comparar
    (diferença total até 10 pontos e no máximo um nível por dimensão); rodar o mesmo relatório
    duas vezes para medir a variação. Recalibrar quando mudar a rubrica ou o modelo.
11. **Independência.** Adaptador substituível (modelo por API ou local, ADR-0015); a plataforma
    funciona integralmente sem IA.

## Consequências

- (+) Feedback qualitativo imediato no autoestudo e treino de debrief, que o PNPT cobra.
- (+) Compatível com ADR-0015 a ADR-0018: nada é exposto antes de `FINISHED`.
- (−) A nota da IA é ruidosa; exige calibração e continua consultiva.
- (−) Mais uma superfície a testar contra instruções embutidas no relatório.
- Novos critérios de aceitação RV-01 a RV-06 (ver especificação v1.1, cap. 15).
