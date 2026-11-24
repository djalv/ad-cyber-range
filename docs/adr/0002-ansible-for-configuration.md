# ADR 0002 — Ansible para configuração de sistemas

- **Status:** Aceito
- **Data:** 2026-11-23
- **Decisores:** Mantenedor da plataforma

## Contexto

A convergência de AD DS, DNS, membros, aplicações e dados sintéticos precisa distinguir operações idempotentes de operações de criação única.

## Decisão

Usar **Ansible** (coleções `microsoft.ad`, `ansible.windows`) para configuração, com playbooks compostos por fase e papéis reutilizáveis. O inventário é derivado dos outputs do provisionamento.

## Consequências

- (+) Idempotência e papéis reutilizáveis por serviço.
- (−) Sleeps fixos tornam o processo frágil; usar verificações de prontidão.
- Após a liberação, a automação não desfaz alterações legítimas do aluno.
