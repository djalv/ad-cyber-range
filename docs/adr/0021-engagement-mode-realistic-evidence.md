# ADR 0021 — Modo Engajamento: objetivos e evidências realistas em vez de flags

- **Status:** Aceito
- **Data:** 2026-11-24
- **Decisores:** Mantenedor da plataforma

## Contexto

Laboratórios clássicos marcam a conclusão com flags. Sistemas reais não têm flags: um
engajamento termina quando a janela contratada acaba e as perguntas do cliente estão
respondidas, inclusive com "não foi possível comprovar no período". O PNPT segue esse modelo
(escopo, relatório e debrief, sem flags), e a especificação já define que Domain Admin não é
objetivo universal (§1) e que a avaliação se baseia em evidências (§8).

No autoestudo não há cliente nem avaliador. Sem flags e sem nada no lugar, perde-se a
verificação objetiva de que o objetivo foi atingido.

## Alternativas consideradas

- **Flags estilo CTF.** Verificação simples e automática, mas treina a caça ao token, não a
  resposta ao cliente, e não mede escopo, falso positivo nem impacto.
- **Só autoavaliação pela rubrica.** Realista, mas sem nenhum insumo objetivo; o aluno avalia o
  próprio trabalho sem referência.
- **Modo Engajamento com verificação escondida (escolhida).** O aluno vê só o que um cliente
  real entregaria; o laboratório mede o que pode ser medido.

## Decisão

1. **Contrato por run.** Cada família publica um `engagement.yaml` com contexto do cliente
   fictício, 2 a 4 perguntas do cliente, escopo, janela de tempo, ações proibidas e condições de
   parada. O engine o instancia por run. "Não comprovado no período, com as tentativas X e Y" é
   uma resposta válida quando documentada.
2. **Fim explícito.** O engajamento termina com `adlab finish` ou ao fim da janela, o que vier
   primeiro: o acesso é revogado e o run vai para `FINISHED`. O temporizador fica no controlador;
   as regras de bloqueio continuam independentes dele (ADR-0012).
3. **Evidência sem flag.** O alvo é um artefato verossímil (planilha de folha fictícia, contrato,
   fatura) com um identificador único por run, derivado do segredo do run e não da seed pública,
   registrado no manifesto privado. Os objetos-alvo têm auditoria (SACL) habilitada.
4. **Relatório estruturado.** Markdown com front matter: resposta a cada pergunta, achados com
   referência ao objeto, identificadores de evidência, impacto e correção. O modelo fica no repo.
5. **Fatos medidos pelo laboratório.** `adlab report` gera `facts.json` com: identificador citado
   válido; eventos de auditoria confirmando o acesso pela identidade do aluno; tentativas fora do
   escopo (bloqueios do firewall atribuídos ao peer do aluno); G4 ainda aprovado ao fim; achados
   que coincidem com distratores do manifesto privado (falsos positivos); tempo usado.
6. **Reteste da correção.** Novo estado opcional `REMEDIATING` após `FINISHED`: o acesso reabre,
   depois de um novo G2, com uma credencial administrativa do lab emitida por run e revogada ao
   fim. O aluno aplica a própria recomendação; `adlab retest` executa a verificação privada da
   condição de risco e o G4. O resultado entra em `facts.json`; o run segue para `DESTROYING`.
7. **Atividade de fundo.** O role `background_activity` simula logons, acesso a compartilhamentos e
   uso de aplicações com contas sintéticas dedicadas, por tarefas agendadas nas VMs existentes
   (sem VM extra no perfil Basic). Essas contas nunca tocam os objetos-alvo e ficam fora da
   apuração de auditoria.

## Consequências

- (+) O treino cobra o que o trabalho real cobra: responder ao cliente, respeitar o escopo, não
  inventar achados e corrigir sem quebrar o negócio.
- (+) Disciplina operacional, validação e parte de Objetivos ganham insumo objetivo.
- (−) Mais trabalho no engine e nos roles: cerca de 4 dias a mais no plano.
- (−) O relatório precisa seguir o modelo estruturado para ser verificável.
- (−) A auditoria aumenta o volume do log de eventos; o run é curto, então o impacto é aceitável.
- Novos critérios de aceitação EG-01 a EG-06 (ver especificação v1.1, cap. 15).
