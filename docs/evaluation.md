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
