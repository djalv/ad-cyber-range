# Catálogo curricular — 32 famílias

Os nomes são **codinomes de famílias**, não os nomes obrigatórios dos domínios gerados. Em modo
Blind, o aluno não recebe a seção que identifica o tema técnico. As topologias são referências
mínimas e podem ser ampliadas desde que as invariantes pedagógicas sejam preservadas. As
contagens de VMs **excluem** a estação de ataque e o controlador de IaC.

Índice legível por máquina: [`scenarios/catalog.yaml`](../scenarios/catalog.yaml).

## Fundamental — 1 domínio; 15–40 identidades; 3–4 VMs

| ID | Codinome | VMs | Tema |
|---|---|---|---|
| AD-01 | Cerberus | 3 | Contas de serviço e Kerberoasting; exposição por gestão inadequada de senhas; gMSA |
| AD-02 | Ghost | 3 | Pré-autenticação Kerberos; exceções de autenticação não revisadas |
| AD-03 | Echo | 4 | Reutilização de credenciais locais; LAPS; contas administrativas separadas |
| AD-04 | Archive | 3 | Permissões de compartilhamento; SMB, ACLs, NTFS, herança |
| AD-05 | Sentinel | 3 | Higiene de contas e políticas de senha; contas obsoletas |
| AD-06 | Locksmith | 3 | ACLs e administração delegada; permissão vs. autoridade |
| AD-07 | Legacy | 3 | Privilégios locais e serviços; fronteira de privilégio local |
| AD-08 | Vault | 4 | Armazenamento de credenciais; Credential Manager, DPAPI |

## Intermediário — 1 domínio; 40–100 identidades; 4–5 VMs

| ID | Codinome | VMs | Tema |
|---|---|---|---|
| AD-09 | Mirror | 4 | NTLM e proteção de canais; assinatura SMB |
| AD-10 | Phantom | 4 | Autenticação NTLM e Pass-the-Hash; matriz identidade × host × acesso |
| AD-11 | Chimera | 4 | Sessões e tickets Kerberos; ciclo de vida de tickets |
| AD-12 | Hydra | 5 | Delegação Kerberos (unconstrained / constrained / RBCD) |
| AD-13 | Monarch | 4 | Administração de GPOs; vínculos, escopo, filtragem |
| AD-14 | Oracle | 5 | SQL Server integrado ao domínio; contas de serviço |
| AD-15 | Bastion | 5 | IIS e identidades de aplicações; pools de aplicação |
| AD-16 | Bloodline | 5 | Grupos aninhados e relações transitivas; análise de grafo (BloodHound) |

## Avançado — 1–3 domínios; 100–250 identidades; 5–7 VMs

| ID | Codinome | VMs | Tema |
|---|---|---|---|
| AD-17 | Crown | 5 | Templates de certificados AD CS; modelo de confiança da PKI |
| AD-18 | Authority | 5 | Administração e segurança da CA; separação de papéis |
| AD-19 | Blacksmith | 5 | LAPS e gMSA; leitores, administradores e hosts autorizados |
| AD-20 | Leviathan | 6 | Gestão de endpoints com MECM; RBAC e segregação administrativa |
| AD-21 | Doppelganger | 5 | Shadow Credentials e identidade; atributos de associação de chaves |
| AD-22 | Dominion | 5 | Replicação e privilégios críticos; direitos de replicação |
| AD-23 | Pandora | 5 | Confiança de tickets e KRBTGT; Golden/Silver Ticket, recuperação |
| AD-24 | Janus | 7 | Relações de confiança entre domínios; direção, transitividade, filtragem de SID |

## Especialista — múltiplos sites; 200–1000 identidades; 7–12 VMs

| ID | Codinome | VMs | Tema |
|---|---|---|---|
| AD-25 | Citadel | 7 | Perímetro e rede interna; DMZ fictícia, segmentação |
| AD-26 | Nexus | 8 | Matriz e filiais; sites, DNS, confiança, acesso entre unidades |
| AD-27 | Ouroboros | 8 | Integração pós-aquisição; identidades duplicadas, trusts |
| AD-28 | Titan | 8 | Segregação IT/OT simulada; zonas, conduítes, administração remota |
| AD-29 | Eclipse | 7 | Integração Windows/Linux; resolução de nomes, autenticação heterogênea |
| AD-30 | Watchtower | 8 | Ambiente monitorado; Sysmon, Defender, coletor (Purple Team) |
| AD-31 | Fort Knox | 10 | Administração segregada; tiering, PAWs, jump servers |
| AD-32 | Ragnarok | 12 | Simulação corporativa integral; múltiplos sites, relatório executivo e técnico |

> **Domain Admin não é o objetivo universal.** Em cada família a meta é comprovar uma exposição
> limitada, identificar uma fronteira de confiança incorreta ou demonstrar uma contramedida.
> Uma rede com mais máquinas não é necessariamente mais difícil.
