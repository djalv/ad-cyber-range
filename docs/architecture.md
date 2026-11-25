# Arquitetura

A arquitetura separa três planos, cada um com regras de comunicação e identidades próprias.
A distinção não é apenas conceitual: credenciais, redes e responsabilidades são diferentes.

```
┌──────────────────────────────── Plano de controle ────────────────────────────────┐
│  adlab (CLI/TUI) · Scenario Engine · state · inventário de runs · scoring           │
│  Executa Terraform/Ansible a partir de um controlador Linux confiável, fora do alvo │
└───────────────┬─────────────────────────────────────────────────────┬──────────────┘
                │ API administrativa                                    │
┌───────────────▼───────────────── Plano de virtualização ─────────────▼──────────────┐
│  Hosts Proxmox (single/cluster/multi-cluster)  |  Backend AWS EC2 (VPC/EC2/EBS)      │
│  Storage, bridges/VLANs, templates aprovados, pools e permissões                     │
└───────────────┬──────────────────────────────────────────────────────────────────────┘
                │ redes do run (default-deny)
┌───────────────▼───────────────────── Plano de exercício ──────────────────────────────┐
│  Domínios, servidores, estações e redes DESCARTÁVEIS · dados fictícios                │
│  LAB-CLIENT · LAB-SERVER · LAB-IDENTITY · LAB-DMZ · LAB-TELEMETRY                      │
└──────────────────────────────────────────────────────────────────────────────────────┘
          ▲ acesso autenticado do aluno via VPN+firewall (fronteira obrigatória)
```

## Componentes e fronteiras

| Componente | Responsabilidade | Limite |
|---|---|---|
| **Proxmox VE** | Executa as máquinas, pools, storage, bridges | Não decide a lógica do cenário |
| **Packer** | Imagens-base versionadas e preparadas | Não incorpora segredos da instância |
| **Terraform** | Cria/remove VMs, discos e rede declarados | Não controla alterações internas do aluno |
| **Ansible** | Converge AD DS, serviços, identidades sintéticas | Idempotente vs. operações de criação |
| **Scenario Engine (`adlab`)** | Compila manifestos, reserva capacidade, coordena fases, registra estados | Libera o exercício só após os gates |
| **Git + CI** | Versiona código, schemas, docs e testes | **Não** armazena credenciais nem evidências |

## Camadas

O código Python (`src/adlab/`) segue uma arquitetura em camadas com portas e adaptadores. As
dependências só apontam para baixo, e isso é um contrato verificado na CI pelo
[import-linter](https://import-linter.readthedocs.io/) (`[tool.importlinter]` no
`pyproject.toml`), não uma convenção:

| Camada | Pacotes | Responsabilidade |
|---|---|---|
| Interfaces | `cli`, `tui`, `assistant` | Ler entrada, chamar o serviço, renderizar |
| Serviço de aplicação | `service` | Casos de uso; compõe domínio e adaptadores; padrões do repositório |
| Adaptadores | `providers`, `networking`, `discovery`, `telemetry` | Falar com Terraform, Proxmox, OPNsense, VPN, WinRM |
| Domínio | `engine`, `validation`, `preflight`, `scoring` | Regras, estados, compilação, gates |
| Modelos | `models` | Contratos de dados (Pydantic) |
| Núcleo compartilhado | `errors`, `settings` | Exceções e caminhos; não dependem de nada |

Regras detalhadas e exemplos em
[`docs/engineering/coding-standards.md`](./engineering/coding-standards.md#2-arquitetura-em-camadas--ci-import-linter--ruff-tid251).

## Plano de endereçamento (ilustrativo)

| Segmento lógico | Exemplo CIDR | Função |
|---|---|---|
| LAB-CLIENT | 172.29.10.0/24 | Estações e acesso inicial autorizado |
| LAB-SERVER | 172.29.20.0/24 | Servidores membros e aplicações |
| LAB-IDENTITY | 172.29.30.0/24 | AD DS, DNS e serviços de identidade |
| LAB-DMZ | 172.29.40.0/24 | Serviços fictícios expostos ao aluno |
| LAB-TELEMETRY | 172.29.50.0/24 | Coleta de eventos, quando prevista |

Tabela ilustrativa; a faixa real resulta do inventário do homelab, do roteamento e das VPNs.
Todas as redes de administração reais ficam **fora** desse endereçamento.

## Modos de execução

| Modo | Uso | Condição |
|---|---|---|
| Single | MVP, cenários pequenos | O cenário cabe em um único cluster/host |
| Distributed | Cenários grandes / múltiplos sites | Conectividade validada e capacidade agregada |
| Blue-green | Preparar B enquanto A está em uso | Cada lado comporta seu cenário, com isolamento |
| Multi-run | Vários exercícios independentes | Quotas, isolamento entre runs, piloto obrigatório |

## Proteção da camada administrativa

- Tokens do Proxmox pertencem a contas de automação **restritas** a pools, templates e storages
  necessários — nunca à identidade usada pelos alunos.
- O state do Terraform é marcado como sensível, protegido em repouso, com acesso restrito, e
  **nunca** é entregue como parte do briefing.
- O controlador mantém **inventário próprio** de instâncias, vinculado a um `run_id`. Antes de
  destruir, confronta o inventário com os identificadores efetivos do provider e as marcações de
  propriedade. Não é aceitável remover VMs por uma busca genérica de prefixo em um host que
  também mantém serviços permanentes.

## Mapeamento para a especificação

A especificação (§13.8) descreve um layout conceitual. Este repositório aplica packaging Python
(src-layout) para o código, mantendo os diretórios de infraestrutura no topo:

| Spec §13.8 | Neste repositório |
|---|---|
| `installer/`, `engine/`, `validation/`, `scoring/`, `telemetry/`, `assistant/`, `providers/`, `networking/` | `src/adlab/<subpacote>/` |
| `packer/`, `terraform/`, `ansible/`, `networking/` (config), `scenarios/`, `schemas/`, `docs/`, `tests/` | diretórios de topo (idênticos) |

A estrutura **não** exige implementar todos os diretórios no primeiro commit: o primeiro fluxo
funcional (imagem → remoção da VM) precede o motor completo.

Ver também: [gates de aceitação](./acceptance-gates.md) · [roadmap](./roadmap.md) ·
[ADRs](./adr/).
