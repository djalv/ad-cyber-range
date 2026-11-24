# Gates de aceitação

Um cenário que **inicia** as VMs mas apresenta problemas de DNS, associação ao domínio ou
dependências de aplicação **não** está pronto. Da mesma forma, um cenário que funciona mas tem
uma rota não autorizada para a rede real deve permanecer **bloqueado**. Os testes rodam antes de
liberar o acesso do aluno e produzem um resultado legível por máquina.

## Gates curriculares e de infraestrutura

| Gate | Critério de aprovação |
|---|---|
| **G0 — Contrato** | Schema válido, versões fixadas, dependências satisfeitas, capacidade reservada |
| **G1 — Infraestrutura** | VMs e discos esperados; redes corretas; sem recursos fora do run |
| **G2 — Contenção** | Testes positivos de caminhos permitidos e **negativos** das fronteiras; sem rotas indevidas |
| **G3 — Identidade** | DNS, relógio, saúde dos DCs, associação ao domínio e identidades sintéticas previstas |
| **G4 — Serviços** | Aplicações e dependências funcionais; usuários autorizados usam recursos de teste |
| **G5 — Currículo** | Invariantes da família confirmadas; briefing sanitizado e rubrica definida |
| **G6 — Ciclo de vida** | Reset e destroy comprovados; ausência de resíduos; liberação de reservas |

## Gates adicionais de liberação (contenção)

| Gate | Resultado obrigatório |
|---|---|
| **G2a — Rotas** | CIDRs sem sobreposição; sem caminho do run para LAN, gestão ou Internet |
| **G2b — VPN** | Aluno autorizado chega somente ao próprio run; identidade revogada não conecta |
| **G2c — Saída** | Tentativas a destinos de teste controlados fora do escopo são bloqueadas (IPv4 **e** IPv6) |
| **G2d — Borda** | Nenhuma administração do gateway, hipervisor ou APIs cloud acessível ao aluno |
| **G2e — Falha** | Interrupção do controlador ou túnel mantém o bloqueio; **kill switch** funciona |
| **G2f — Limpeza** | Rotas, regras, chaves, discos e recursos efêmeros reconciliados após destroy |

## Princípios

- Um `ping` bem-sucedido ou uma única porta aberta **não** provam isolamento. Os testes negativos
  usam **destinos de controle próprios**, nunca varreduras de redes de terceiros.
- UNKNOWN em uma verificação obrigatória de segurança impede a liberação, assim como FAIL.
- Qualquer falha de gate de contenção coloca o run em **QUARANTINED**. Reabertura exige novo G2.
- A versão endurecida de um cenário deve ter testes **positivos** para acesso legítimo e
  **negativos** para a exposição que se deseja corrigir.

## Critérios adicionais de aceitação (instalação e IA)

Testes de instalação (`I-01…I-04`), de rede/VPN (`N-01…N-05`) e de integração com IA
(`AI-01…AI-08`) complementam os gates acima. Exemplos:

- **I-01** Instalar em ambiente limpo → plano explícito; nenhuma VM vulnerável acessível antes
  dos gates.
- **N-02** Revogar peer com conexão ativa → novos fluxos bloqueados; estados encerrados e
  verificados.
- **AI-04** Inserir instruções maliciosas em mensagens/logs → nenhuma ação não cadastrada é
  executada.
- **AI-08** Provocar falha de isolamento ou exceder limite de custo → o engine bloqueia a
  operação independentemente da recomendação da IA.

A CI executa validação de schemas, testes unitários do compilador, lint de IaC e testes de
dependências a cada mudança. A integração com Proxmox exige um runner **segregado** e recursos
de teste; **nunca** roda automaticamente em hosts de produção.
