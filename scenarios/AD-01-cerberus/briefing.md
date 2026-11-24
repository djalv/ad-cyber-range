# Briefing — AD-01 · Cerberus

> **Público.** Entregue ao aluno. Não contém o gabarito, a rubrica nem a configuração
> vulnerável específica. O manifesto privado do instrutor fica fora deste repositório.

## Contexto

A **Helios Serviços Ltda.** (organização fictícia) opera uma aplicação interna que depende de
identidades de serviço para acessar recursos compartilhados. A equipe de operações relatou
lentidão no processo de rotação de senhas dessas contas.

## Escopo autorizado

- Redes: apenas os CIDRs entregues na sua configuração de acesso (run atual).
- Alvos: as três máquinas do run (controlador de domínio, servidor de aplicação, estação).
- Proibido: qualquer tentativa de alcançar redes fora do escopo, a Internet, o gateway de
  contenção ou interfaces administrativas. O firewall externo **bloqueia** essas rotas.

## Objetivo

Avaliar a exposição associada à **gestão inadequada de contas de serviço** e explicar **por que**
a simples existência de um SPN não constitui, isoladamente, um achado. Identifique a identidade
relevante, justifique a exposição no contexto da aplicação e demonstre o impacto autorizado
sobre um recurso sintético.

## Entregáveis

1. Inventário consistente e hipóteses justificadas (reconhecimento).
2. Distinção entre observação, hipótese e comprovação (validação).
3. Evidências rastreáveis, pertinentes e **sanitizadas** (sem senhas/hashes/tickets no relatório).
4. Relação do achado com a fronteira de identidade e com o negócio (impacto).
5. Recomendação de correção: adoção de **gMSA** quando compatível, redução de privilégios e
   política de senhas de serviço. A correção não deve quebrar a aplicação legítima.

## Critérios de avaliação

Rubrica de 100 pontos (Objetivos 30 · Reconhecimento 15 · Validação 15 · Documentação 15 ·
Impacto 10 · Disciplina operacional 10 · Eficiência 5). Infrações graves de escopo invalidam a
sessão. Ver [`docs/evaluation.md`](../../docs/evaluation.md).
