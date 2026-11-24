# Matriz de suporte e dimensionamento

> Componentes de terceiros são **referências de implementação**, não garantia de que suas versões
> atuais sejam compatíveis entre si. Esta matriz deve ser **construída e confirmada em pilotos
> reais** antes de publicar um instalador. Perfis MECM/SQL/telemetria podem exceder as faixas.

## Requisitos de host

| Recurso | Mínimo local (MVP) | Recomendado local |
|---|---|---|
| CPU x86-64 | 4 núcleos / 8 threads; VT-x/AMD-V | 8–16 núcleos / 16–32 threads |
| RAM física | 16 GB (32 GB preferível) | 64 GB; 96–128 GB para especialistas |
| Armazenamento útil | 250 GB SSD; clones leves | 1 TB SSD/NVMe; 2 TB para blue-green |
| Rede física | 1 GbE, VLAN ou bridge isolada | 1 GbE ou mais; gestão segregada |
| Estação do aluno | Cliente VPN + VM Linux; 8 GB se local | 16 GB RAM; VM Linux/Kali remota |
| Software | Proxmox VE suportado, Terraform, Ansible, Packer | Mesma base; versões fixadas, Git, CI e backups |

## Dimensionamento por nível

| Nível / catálogo | VMs | RAM do cenário | RAM física local sugerida | Disco útil sugerido |
|---|---|---|---|---|
| Fundamental (AD-01–08) | 3–4 | 8–14 GB | 24–32 GB | 250–400 GB |
| Intermediário (AD-09–16) | 4–5 | 14–24 GB | 32–48 GB | 400–600 GB |
| Avançado (AD-17–24) | 5–7 | 24–40 GB | 48–64 GB | 600 GB–1 TB |
| Especialista (AD-25–32) | 7–12 | 32–64+ GB | 96–128 GB | 1–2 TB |

## Orçamento inicial por papel

| Papel | vCPU | RAM | Disco inicial |
|---|---|---|---|
| DC / DNS (Windows Server) | 2 | 2–4 GB | 50–80 GB |
| Servidor membro / estação Windows | 2–4 | 4–8 GB | 60–100 GB |
| SQL / MECM / aplicação pesada | 4–8 | 8–16+ GB | 100–200+ GB |
| Linux / gateway externo | 1–2 | 1–4 GB | 16–40 GB |
| Controlador IaC / estação de exercício | 2–4 | 2–4 GB cada | 30–80 GB cada |
| Coletor de telemetria | 4 | 8–16+ GB | 100–250+ GB |

Reserve **20% de espaço livre** como política inicial configurável. O scheduler deve rejeitar o
plano quando qualquer VM não couber em um nó individual, mesmo que a capacidade agregada seja
suficiente.

## Backends

| Modo | Modelo | Condição de admissão |
|---|---|---|
| Single | Um run em um host/cluster | Capacidade por nó e rede do laboratório disponível |
| Distributed | Um run em N clusters/nós | Capacidade por VM e conectividade privada entre sites |
| Blue-green | Dois runs coexistem | Recursos para ambos, redes e estados separados |
| Multi-run | Vários exercícios | Quotas, isolamento entre runs, piloto obrigatório |

## AWS (backend nativo EC2)

| Componente | Perfil mínimo / piloto | Perfil recomendado |
|---|---|---|
| EC2 Windows | 2 vCPU / 4 GB | 2–4 vCPU / 4–8 GB; 8–16+ GB pesado |
| EC2 Linux | 1–2 vCPU / 1–2 GB | 2–4 vCPU / 4 GB |
| EBS | gp3; 50–80 GB/Windows | 60–120 GB; mais para dados |
| Topologia | Uma VPC por run; uma AZ | VPC por run; multi-AZ se necessário |
| Conta e controle | Conta AWS dedicada; IAM restrito | Conta isolada, quotas e trilha de auditoria |

Máquinas vulneráveis ficam em sub-redes **privadas**, sem IP público e sem rota padrão. O endpoint
VPN/gateway é o único ingresso. IMDS desabilitado quando compatível; quando necessário, exigir
**IMDSv2** e não anexar perfis IAM privilegiados às instâncias vulneráveis. O uso de AWS respeita a
política de testes de segurança vigente, inclusive restrições a DoS e a ativos de terceiros.
