# Briefing — AD-03 · Echo

> **Público.** Entregue ao aluno. Sem gabarito, rubrica ou configuração vulnerável específica.

## Contexto

O suporte técnico da **Echo Contadores** (organização fictícia) mantém máquinas com processos
de administração local inconsistentes. Nomes de conta parecidos aparecem em hosts diferentes.

## Escopo autorizado

- Redes: apenas os CIDRs da sua configuração de acesso do run.
- Alvos: as quatro máquinas do run (controlador, dois servidores membros, estação).
- Proibido: redes fora do escopo, Internet, gateway de contenção e interfaces administrativas.

## Objetivo

Documentar **quais recursos fictícios estão efetivamente acessíveis** e distinguir logon,
associação administrativa e execução elevada. Demonstre que **nomes semelhantes em hosts
diferentes não significam que as contas sejam a mesma identidade**. Comprove o acesso indevido
sem interromper a administração legítima.

## Entregáveis

1. Matriz de identidade × host × acesso comprovado.
2. Distinção entre credencial local e de domínio, com evidência.
3. Evidências sanitizadas (sem material de autenticação no relatório).
4. Recomendação: **Windows LAPS**, credenciais independentes e contas administrativas separadas.

## Critérios de avaliação

Rubrica de 100 pontos (ver [`docs/evaluation.md`](../../docs/evaluation.md)). A correção deve
impedir o acesso indevido **sem** interromper a administração legítima.
