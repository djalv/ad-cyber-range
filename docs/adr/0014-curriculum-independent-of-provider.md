# ADR 0014 — Contrato curricular independente do provider

- **Status:** Aceito
- **Data:** 2026-11-23
- **Decisores:** Mantenedor da plataforma

## Contexto

As definições de laboratório não podem referenciar identificadores fixos de VMs que só existem em uma instalação.

## Decisão

O **contrato curricular** (manifesto de família + schema) é independente do provider: referencia papéis e capacidades, não IDs de VM. O compilador resolve o manifesto em Terraform/Ansible específicos do backend.

## Consequências

- (+) Portabilidade entre Proxmox e AWS; um cenário pode ser validado/experimental/descontinuado independentemente da versão da plataforma.
- (−) Camada de compilação a mais entre manifesto e execução.
