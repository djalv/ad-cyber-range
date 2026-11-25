# AD Cyber Range

> Plataforma de treinamento em **segurança de identidade / Active Directory** construída
> sobre instâncias **descartáveis**: cada exercício é provisionado, validado, usado e
> destruído — e reconstruído a partir de imagens confiáveis, nunca de máquinas recém-comprometidas.

[![CI](https://github.com/djalv/ad-cyber-range/actions/workflows/ci.yml/badge.svg)](https://github.com/djalv/ad-cyber-range/actions/workflows/ci.yml)
[![IaC Validate](https://github.com/djalv/ad-cyber-range/actions/workflows/iac-validate.yml/badge.svg)](https://github.com/djalv/ad-cyber-range/actions/workflows/iac-validate.yml)
[![Schema](https://github.com/djalv/ad-cyber-range/actions/workflows/schema-validate.yml/badge.svg)](https://github.com/djalv/ad-cyber-range/actions/workflows/schema-validate.yml)
[![License: Apache-2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](./LICENSE)
[![Status: specification](https://img.shields.io/badge/status-specification%20%2F%20M0-orange.svg)](./docs/roadmap.md)

---

## ⚠️ Aviso de uso responsável

Este projeto cria, de forma controlada, **ambientes deliberadamente vulneráveis**. Ele serve
para **estudo, treinamento e defesa autorizados** em infraestrutura própria ou expressamente
autorizada, **isolada de sistemas de produção**. Não é um manual de exploração nem um produto
pronto para uso multi-inquilino na Internet.

- Todas as contas, dados e organizações dos cenários são **fictícios**.
- Nenhuma VM vulnerável deve ter IP público ou rota para redes reais — o isolamento é um
  requisito de aceitação, não uma recomendação (ver [SECURITY.md](./SECURITY.md) e
  [gates de contenção](./docs/acceptance-gates.md)).
- Leia a [Política de Segurança](./SECURITY.md) **antes** de provisionar qualquer coisa.

---

## O que é

Um laboratório convencional de AD é construído uma única vez: a mesma pessoa que o monta já
conhece a topologia antes de treinar. A proposta aqui é tratar **cada exercício como uma
instância descartável**: a infraestrutura permanente contém apenas o necessário ao
provisionamento; o domínio, os servidores e os dados fictícios pertencem à instância e são
removidos ao final.

O catálogo inicial tem **32 famílias de cenários** em quatro níveis (Fundamental,
Intermediário, Avançado, Especialista). A família define as competências e as invariantes;
cada instância concreta recebe nomes, endereços e objetos próprios a partir de uma `seed`
reproduzível. **Domain Admin não é o objetivo universal** — a meta de cada briefing é
comprovar uma exposição limitada, identificar uma fronteira de confiança incorreta ou
demonstrar a eficácia de uma contramedida.

## Arquitetura em uma imagem

```
┌─────────────────┐     ┌──────────────────────┐     ┌──────────────────────────┐
│ Aluno / VM de    │     │  VPN + firewall       │     │  Redes do run (exercício) │
│ treino (Kali)    │────▶│  externo (OPNsense +  │────▶│  LAB-CLIENT / LAB-SERVER  │
│                  │     │  WireGuard)           │     │  LAB-IDENTITY / LAB-DMZ   │
└─────────────────┘     └──────────────────────┘     │  LAB-TELEMETRY            │
   plano de controle         fronteira obrigatória    └──────────────────────────┘
   (Terraform/Ansible         (default-deny, kill        máquinas descartáveis
    fora do alvo)              switch, egress=false)
```

Três planos **separados** por regras e identidades próprias:

| Plano | Conteúdo | Quem mantém |
|---|---|---|
| **Controle** | Scenario Engine (`adlab`), state, inventário de runs | Mantenedor |
| **Virtualização** | Hosts Proxmox / backend AWS EC2, storage, bridges | Mantenedor |
| **Exercício** | Domínios, servidores e redes **descartáveis** | Gerado por instância |

Detalhes em [`docs/architecture.md`](./docs/architecture.md).

## Stack

| Camada | Tecnologia | Papel |
|---|---|---|
| Imagens | **Packer** | Templates Windows Server / cliente / Linux versionados |
| Provisionamento | **Terraform** (provider `bpg/proxmox`, AWS) | Cria/remove VMs, discos, redes declaradas |
| Configuração | **Ansible** (`microsoft.ad`, `ansible.windows`) | AD DS, DNS, membros, dados sintéticos |
| Orquestração | **`adlab`** — CLI/TUI em Python (Typer, Textual, Pydantic, Jinja2, Ansible Runner) | Compila manifestos, reserva capacidade, coordena fases |
| Acesso | **WireGuard** + **OPNsense** (Tailscale/Headscale como opção futura) | Canal autenticado + fronteira de contenção |
| Backend | **Proxmox VE** (single / cluster / multi-cluster) ou **AWS EC2** | Execução das máquinas |
| Assistente (opcional) | **MCP local** (P1) | Diagnóstico e planejamento assistido por IA, sem executar nada por conta própria |

## Ciclo de vida de um run

```
PLANNED → PROVISIONING → CONFIGURING → VALIDATING → READY/ACTIVE → FINISHED → DESTROYING/DESTROYED
                                                          └── FAILED / QUARANTINED (acesso bloqueado)
```

O acesso do aluno só é liberado **depois** que todos os [gates](./docs/acceptance-gates.md)
(G0–G6 + G2a–G2f) passam. Qualquer falha de contenção coloca o run em quarentena.

## Interface `adlab` (proposta)

> Comandos são **especificação de interface**, não de um produto já implementado. Veja o
> estado real em [`docs/roadmap.md`](./docs/roadmap.md) (estamos em **M0**).

```bash
adlab init                         # configuração interativa do ambiente
adlab doctor                       # verifica dependências e capacidade (sem mutação)
adlab catalog                      # lista as 32 famílias, compatibilidade e estado
adlab plan    AD-01 --placement single
adlab deploy  AD-01 --mode blind --seed 82914
adlab status                       # fase corrente + resultado de cada gate
adlab vpn export  <run-id>         # emite configuração de acesso autorizada
adlab reset   <run-id>             # recria a instância a partir das imagens aprovadas
adlab next    --mode blind         # avança para o próximo cenário validado
adlab report  <run-id>             # gera relatório + evidências sanitizadas
adlab destroy <run-id>             # revoga acesso e destrói somente o run
```

## Início rápido (quando houver M1)

```bash
# 1. Pré-requisitos: ver docs/guides/getting-started.md e docs/support-matrix.md
# 2. Instalar a CLI (ambiente de controle, NÃO uma VM vulnerável)
pipx install .            # ou: pip install -e ".[dev]"

# 3. Validar o ambiente antes de qualquer provisionamento
adlab doctor

# 4. Planejar e implantar o cenário MVP
adlab plan   AD-01 --placement single
adlab deploy AD-01 --mode guided
```

Hoje, o que **já funciona** neste repositório:

```bash
make setup          # instala a CLI em modo dev + hooks de pre-commit
make validate       # valida todos os manifestos de cenário contra o JSON Schema
make test           # testes unitários (pytest)
make lint           # ruff + yamllint + ansible-lint + terraform fmt -check
adlab catalog       # imprime o catálogo a partir de scenarios/catalog.yaml
```

## Estrutura do repositório

```
ad-cyber-range/
├── src/adlab/           # aplicação Python: CLI, engine, preflight, validation, scoring…
│   ├── cli/             #   superfície de comandos (Typer)
│   ├── engine/          #   compilação de manifestos, placement, ciclo de vida
│   ├── providers/       #   adaptadores Proxmox / AWS
│   ├── networking/      #   adaptadores de firewall e VPN (OPNsense / WireGuard)
│   ├── preflight/       #   verificações PASS/WARN/FAIL/UNKNOWN sem mutação
│   ├── validation/      #   gates de contenção e testes de aceitação
│   ├── scoring/         #   rubricas e avaliação
│   ├── telemetry/       #   registros e observabilidade
│   ├── assistant/       #   adaptador MCP (opcional, somente leitura por padrão)
│   └── models/          #   contratos Pydantic (schema dos manifestos)
├── packer/              # templates de imagem-base (Windows/Linux)
├── terraform/           # módulos e stacks de provisionamento
├── ansible/             # roles e playbooks por fase
├── networking/          # configuração de referência OPNsense + WireGuard
├── scenarios/           # catálogo + manifestos declarativos por família
├── schemas/             # JSON Schema dos contratos (scenario, installation)
├── docs/                # arquitetura, guias, ADRs, matriz de suporte, roadmap
├── tests/               # unitários e de integração
└── scripts/             # utilitários de desenvolvimento
```

O mapeamento desta estrutura para o layout conceitual da especificação (§13.8) está em
[`docs/architecture.md`](./docs/architecture.md#mapeamento-para-a-especificação). A estrutura
**não** exige implementar todos os diretórios no primeiro commit: o primeiro fluxo funcional
(imagem → remoção da VM) precede o motor completo.

## Catálogo (32 famílias)

| Nível | Famílias | Topologia típica |
|---|---|---|
| Fundamental | AD-01 … AD-08 | 1 domínio; 15–40 identidades; 3–4 VMs |
| Intermediário | AD-09 … AD-16 | 1 domínio; 40–100 identidades; 4–5 VMs |
| Avançado | AD-17 … AD-24 | 1–3 domínios; 100–250 identidades; 5–7 VMs |
| Especialista | AD-25 … AD-32 | Múltiplos sites; 200–1000 identidades; 7–12 VMs |

Lista completa, codinomes e temas em [`docs/catalog.md`](./docs/catalog.md) e no índice
legível por máquina [`scenarios/catalog.yaml`](./scenarios/catalog.yaml).

## Avaliação

Cada exercício tem um **briefing público** (contexto, escopo, objetivo) e um **manifesto
privado do instrutor** (condições esperadas, rubrica). A rubrica soma 100 pontos:

| Dimensão | Pontos |
|---|---|
| Objetivos | 30 |
| Reconhecimento | 15 |
| Validação | 15 |
| Documentação | 15 |
| Impacto | 10 |
| Disciplina operacional | 10 |
| Eficiência | 5 |

Pontos **não** são atribuídos à mera execução de ferramentas — a qualidade do raciocínio e a
avaliação de impacto exigem revisão humana. Detalhes em
[`docs/evaluation.md`](./docs/evaluation.md).

## Roadmap (resumo)

| Marco | Entrega |
|---|---|
| **M0 — Fundação** *(atual)* | Schemas, `adlab init/doctor/plan`, laboratório piloto, matriz de versões |
| M1 — MVP | Proxmox standalone, OPNsense + WireGuard, **AD-01** e **AD-03**: deploy/reset/destroy aprovados |
| M2 — Serviços | AD-06, AD-09, AD-14; papéis reutilizáveis (identidade, arquivos, aplicações) |
| M3 — Identidade avançada | AD-17, AD-24: PKI/AD CS e múltiplos domínios; testes intersite |
| M4 — Observabilidade | AD-30: logs, avaliação e repetição defensiva (Purple Team) |
| M5 — Catálogo | 24 famílias restantes, publicadas por lotes com piloto |
| M6 — Otimização | Blue-green, scheduler, quotas, snapshots coordenados, métricas |

Detalhe em [`docs/roadmap.md`](./docs/roadmap.md). Decisões em [`docs/adr/`](./docs/adr/).

## Como contribuir

Pull requests pequenos, com **revisão independente** (segurança + qualidade pedagógica) e CI
verde. Veja [CONTRIBUTING.md](./CONTRIBUTING.md) e o
[Código de Conduta](./CODE_OF_CONDUCT.md). Para propor um cenário, use o template de issue
“Scenario proposal”. Assistentes de IA e ferramentas de análise: o contexto do projeto e a
forma de classificar achados estão em [AGENTS.md](./AGENTS.md).

## Licença e créditos

Código e dados sintéticos sob **[Apache-2.0](./LICENSE)** (ver [NOTICE](./NOTICE)). O projeto
**não** redistribui ISOs proprietárias, imagens de Windows nem chaves de licença — o operador
fornece mídias e licenças válidas. GOAD e Ludus inspiram decisões de arquitetura; a reutilização
de componentes de terceiros exige revisão das respectivas licenças.

Este projeto pode apoiar estudos de **PNPT, CRTP e CRTO**, mas não utiliza conteúdo privado de
exames nem representa cobertura oficial dessas certificações.

Referências técnicas completas em [`docs/references.md`](./docs/references.md). Especificação
técnica completa (v1.1, com o capítulo 15 sobre engajamento e avaliação):
[`docs/spec/`](./docs/spec/).
