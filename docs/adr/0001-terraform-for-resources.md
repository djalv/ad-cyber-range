# ADR 0001 — Terraform para recursos de infraestrutura

- **Status:** Aceito
- **Data:** 2026-11-23
- **Decisores:** Mantenedor da plataforma

## Contexto

Precisamos criar e remover VMs, discos e redes de forma declarativa, auditável e reproduzível, sem acoplar a lógica do cenário à criação de recursos.

## Decisão

Usar **Terraform** como camada de provisionamento (provider `bpg/proxmox` e AWS). O módulo não conhece a história do exercício nem as respostas esperadas; recebe uma descrição de VM (papel, imagem, CPU, RAM, disco, redes, destino, `run_id`).

## Consequências

- (+) Plano antes da aplicação; state auditável; destroy confiável.
- (−) State sensível exige proteção em repouso e nunca é entregue ao aluno (ver ADR-0012).
- Alterações internas feitas pelo aluno **não** são controladas pelo Terraform.
