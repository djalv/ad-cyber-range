# Avaliação, observabilidade e evidências

## Modos de treinamento

O mesmo cenário pode ter níveis diferentes de divulgação **sem alterar a topologia**:

| Modo | O que revela |
|---|---|
| **Guided** | Tema e referências |
| **Standard** | Contexto e meta |
| **Blind** | Oculta as configurações frágeis |
| **Exam** | Adiciona regras de prazo e relatório |
| **Red Team** | Privilegia objetivos de negócio e disciplina operacional |
| **Purple Team** | Permite estudar eventos e contramedidas (telemetria compartilhada) |

Em Blind e Exam, o operador conhece apenas a identificação pública da instância; um serviço
separado guarda o **manifesto do instrutor**.

## Rubrica (100 pontos)

| Dimensão | Pontos | Evidência de desempenho |
|---|---|---|
| Objetivos | 30 | Comprovação do objetivo específico, dentro do escopo |
| Reconhecimento | 15 | Inventário consistente e hipóteses justificadas |
| Validação | 15 | Distingue observação, hipótese e comprovação |
| Documentação | 15 | Evidências rastreáveis, pertinentes e sanitizadas |
| Impacto | 10 | Relaciona o achado à fronteira e ao negócio |
| Disciplina operacional | 10 | Respeita limites e preserva disponibilidade |
| Eficiência | 5 | Prioriza investigação sem sacrificar rigor |

## Modo Engajamento (ADR-0021)

Não há flags. Cada run entrega um contrato do cliente fictício (`engagement.yaml`) com
perguntas, escopo, janela de tempo e ações proibidas. O engajamento termina com `adlab finish`
ou ao fim da janela; "não comprovado no período" é resposta válida quando documentada.

O laboratório mede o que pode ser medido e grava em `runs/<id>/facts.json`:

| Dimensão | Insumo objetivo do laboratório | Julgamento humano ou da IA |
|---|---|---|
| Objetivos | Identificador do artefato-alvo válido + evento de auditoria do acesso | A resposta atende à pergunta do cliente? |
| Reconhecimento | Objetos citados existem no run | Qualidade das hipóteses |
| Validação | Falsos positivos: achados que coincidem com distratores | Observação × hipótese × comprovação |
| Documentação | Relatório completo no modelo estruturado | Clareza e sanitização |
| Impacto | — | Relação com o negócio |
| Disciplina operacional | Tentativas fora do escopo (log do firewall); G4 aprovado no fim | — |
| Eficiência | Tempo usado × janela | Priorização |

Depois do `finish`, o estado opcional `REMEDIATING` permite aplicar a correção recomendada;
`adlab retest` confirma se a condição de risco sumiu e se o serviço legítimo continua de pé.

## Revisão assistida por IA (ADR-0022)

`adlab review <run>` só existe depois do `finish`. Uma identidade de revisor separada recebe o
relatório, a rubrica ancorada, o manifesto do instrutor e `facts.json`, e devolve
`review.json` com nota e justificativa por dimensão. Os fatos do laboratório prevalecem, a nota
é consultiva e a decisão final é humana. O debrief simulado (a IA no papel do executivo do
cliente) é opcional. Antes de confiar nas notas, calibre com ao menos 3 relatórios corrigidos à
mão.

Pontos **não** são atribuídos à mera execução de ferramentas. Marcadores objetivos podem ser
verificados pelo sistema, mas a qualidade do raciocínio, a avaliação de impacto e a clareza do
relatório exigem **revisão humana**. Infrações graves de escopo invalidam a sessão
independentemente da nota.

## Separação público × privado

| Artefato | Local |
|---|---|
| Briefing público (contexto, escopo, objetivo) | `scenarios/AD-XX-*/briefing.md` (repo) |
| Manifesto do instrutor (condições esperadas, gabarito, seed reveladora, rubrica detalhada) | **Fora** do repositório público — serviço privado do instrutor |
| Evidências do exercício | `evidence/`/`runs/` locais, **git-ignored**; nunca em issues públicas |

Segredos de infraestrutura são gerados independentemente da `seed` pública, de modo que a
reprodução do desenho não implique reutilização de credenciais operacionais.

## Evidências e telemetria

Artefatos recomendados: **scope register**, **asset register**, **evidence ledger** e o
relatório técnico. O registro de evidências indica `run_id`, data/hora, host fictício,
identidade observada, descrição e referência ao arquivo sanitizado. **Senhas, hashes, tickets,
tokens e chaves nunca entram** nas capturas ou nos logs destinados ao aluno. A retenção é
definida no contrato da sessão.

No modo Purple Team, a atividade pode ser repetida em uma variante endurecida para observar
quais eventos e resultados mudaram — demonstrando se a recomendação realmente corrige o problema
sem quebrar o serviço legítimo.
