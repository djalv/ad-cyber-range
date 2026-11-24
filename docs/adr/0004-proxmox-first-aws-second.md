# ADR 0004 — Proxmox como primeiro backend; AWS EC2 como segundo

- **Status:** Aceito
- **Data:** 2026-11-23
- **Decisores:** Mantenedor da plataforma

## Contexto

O MVP precisa rodar em homelab acessível; uma evolução para cloud deve existir sem reaprender a CLI.

## Decisão

**Proxmox VE** é o primeiro backend (single/cluster/multi-cluster). **AWS EC2** é a segunda família de implantação (VPC/EC2/EBS nativos, sem instalar Proxmox dentro). A escolha de backend não altera o contrato curricular.

## Consequências

- (+) Caminho local barato e caminho cloud sob demanda.
- (−) Dois conjuntos de adaptadores e matrizes de suporte; cenários que dependem de rede local exigem variante cloud validada ou declaração de indisponibilidade.
