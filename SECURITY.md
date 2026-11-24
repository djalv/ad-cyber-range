# Política de Segurança

Este projeto constrói **ambientes deliberadamente vulneráveis** para treinamento. A segurança
aqui tem dois lados: (1) a segurança do **código e da plataforma de controle** e (2) o
**isolamento** dos ambientes de exercício. Ambos são requisitos, não recomendações.

## Princípios de isolamento (requisitos de aceitação)

O laboratório só pode ser liberado ao aluno quando os [gates de contenção](./docs/acceptance-gates.md)
passam. Em particular:

- **`internet_egress: false` por padrão.** Máquinas vulneráveis não têm IP público nem rota
  padrão para a Internet ou redes reais.
- **Política `default-deny`.** Só são permitidos os CIDRs e serviços previstos no escopo do run.
- **Fronteira obrigatória.** O acesso do aluno passa por VPN (WireGuard) + firewall externo
  (OPNsense). O gateway de contenção **não** faz parte do conjunto de alvos.
- **Kill switch.** Falha do controlador, da VPN ou do gateway deve **manter** o bloqueio —
  nunca produzir acesso implícito.
- **Planos separados.** Tokens do Proxmox, state do Terraform e credenciais ficam **fora** das
  redes vulneráveis e nunca são entregues no briefing do aluno.
- **Dados fictícios.** Nenhum dado real de produção, credencial real ou PII entra nos cenários.

Antes de provisionar qualquer coisa, confirme o escopo com a [matriz de suporte](./docs/support-matrix.md)
e o guia [getting-started](./docs/guides/getting-started.md).

## Segredos

- **Nunca** faça commit de tokens, chaves privadas, arquivos de state do Terraform, inventários
  com senhas, `*.tfvars` preenchidos, perfis de WireGuard emitidos ou evidências de exercícios.
- O `.gitignore` bloqueia os padrões conhecidos; o hook de pre-commit roda
  [gitleaks](https://github.com/gitleaks/gitleaks) para detecção de segredos.
- Segredos de infraestrutura são gerados **independentemente** da `seed` pública do cenário.

## Versões suportadas

Enquanto o projeto está em fase de especificação (**M0–M1**), apenas a branch `main` recebe
correções de segurança. Uma política de versões estável será publicada a partir de M6.

| Versão | Suporte |
|---|---|
| `main` (pré-release) | ✅ correções de segurança |
| tags `< v1.0.0` | ⚠️ sem garantia |

## Como relatar uma vulnerabilidade

**Não** abra uma issue pública para vulnerabilidades.

1. Use **GitHub Security Advisories** → aba *Security* → *Report a vulnerability* (preferencial), ou
2. Envie um e-mail para o mantenedor com o pacote de diagnóstico sanitizado.

Inclua: versões afetadas, passos de reprodução, impacto e, se possível, uma correção sugerida.
**Não** inclua evidências de exercícios reais, segredos ou um exploit funcional passo a passo —
descreva a **classe** do problema.

Prazo-alvo de resposta inicial: **7 dias**. Divulgação coordenada após a correção.

## Escopo

Em escopo: a CLI `adlab`, os módulos de IaC, os schemas, os gates de contenção, o adaptador MCP
e a configuração de rede de referência. Fora de escopo: a vulnerabilidade **intencional** dos
cenários (esse é o propósito do produto) e componentes de terceiros (reporte ao projeto de origem).
