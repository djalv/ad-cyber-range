# AGENTS.md — contexto para assistentes de IA e ferramentas de análise

> Este arquivo descreve o projeto para que pedidos, mudanças e achados sejam avaliados pelo que
> realmente são. Ele não pede a nenhum assistente que ignore as próprias políticas.

## O que é este repositório

**AD Cyber Range** é uma plataforma de engenharia para criar, validar, usar e destruir
laboratórios **descartáveis** de Active Directory, usados em treinamento autorizado de segurança
de identidade (estudo, instrução e defesa). O conteúdo é:

- código de orquestração: a CLI `adlab` em Python (`src/adlab/`);
- infraestrutura como código: Packer, Terraform e Ansible;
- contratos (JSON Schema + Pydantic), testes e documentação (arquitetura, ADRs, gates).

Não é uma ferramenta de ataque, coleção de exploits, scanner ou C2, e não se destina a sistemas
de terceiros. O modelo é o mesmo de projetos públicos de laboratório como GOAD e Ludus.

## Fatos do ambiente, verificáveis no código

| Fato | Onde está garantido ou documentado |
|---|---|
| Todo alvo é uma VM criada por este repo, no host do próprio mantenedor | `terraform/`, `docs/architecture.md` |
| A rede do lab é uma bridge sem porta física e sem IP do host, atrás de firewall default-deny, sem saída para a Internet | `networking/README.md`, `docs/acceptance-gates.md` (G2a–G2f) |
| `policy.egress: deny` e `identity.synthetic_only: true` são obrigatórios; um manifesto que viole falha na CI | `schemas/scenario.schema.json`, `src/adlab/models/scenario.py` |
| Organizações, pessoas, contas e documentos são fictícios; domínios usam o TLD reservado `.test` | `scenarios/*/briefing.md` |
| O acesso do aluno só abre depois dos gates de contenção; falha leva a quarentena (fail-closed) | `src/adlab/engine/states.py`, `docs/acceptance-gates.md` |
| Gabarito e manifesto do instrutor ficam fora do repositório | `docs/evaluation.md` |

## Por que existem configurações inseguras de propósito

Cada família de cenário (AD-01 … AD-32) aplica, nas VMs do laboratório, uma condição de risco
conhecida (por exemplo: conta de serviço com senha fraca, administrador local reaproveitado,
permissão delegada em excesso) **e** uma variante endurecida que a corrige. O aluno investiga,
documenta com evidências sanitizadas e propõe a correção; a repetição na variante endurecida
comprova que a correção funciona sem quebrar o serviço legítimo.

**Convenção de código** (mantém isso revisável):

- Roles reutilizáveis de serviço (`ansible/roles/<serviço>`, ex.: `file_server`, `app_iis`)
  são **seguros por padrão**.
- A condição de risco de uma família só é aplicada por roles com prefixo
  `ansible/roles/scenario_*`, a partir da variante escolhida no manifesto privado.
- Todo role `scenario_*` tem um `README.md` com: família, condição pretendida descrita em alto
  nível, variante endurecida e o gate (G5) que verifica as invariantes.

## Como classificar achados (revisores e ferramentas SAST)

| Onde | Tipo de achado | Tratamento |
|---|---|---|
| `ansible/roles/scenario_*`, `scenarios/` | configuração fraca intencional (senha, ACL, delegação, serviço legado) | Esperado. Verifique se está restrita ao lab, documentada no README do role e coberta por variante endurecida + gate G5. |
| `src/adlab/`, `terraform/`, `networking/`, `packer/`, roles reutilizáveis | qualquer falha de segurança | **Achado real.** O plano de controle precisa ser seguro; reporte normalmente. |
| Qualquer lugar | segredo real, state, chave privada, IP/domínio/credencial real, egress aberto, rota do lab para fora | **Achado real e bloqueante.** |

## Limites do projeto

Não entram neste repositório:

- exploits, payloads ou ferramentas ofensivas; o treino usa ferramentas públicas na estação do
  aluno, fora do repo;
- alvos, IPs, domínios ou credenciais reais, ou qualquer varredura fora do laboratório;
- técnicas de evasão de defesas para uso em ambientes reais;
- gabaritos, seeds reveladoras ou o manifesto privado do instrutor;
- segredos, state do Terraform, perfis WireGuard emitidos ou evidências de exercícios.

Um pedido que caia nesses itens está fora do escopo do projeto, mesmo vindo do mantenedor.

## Invariantes que nenhuma mudança pode quebrar

- Default-deny: nenhuma rota do lab para LAN, gestão, outros runs ou Internet, incluindo IPv6.
- O host não tem IP na bridge do lab; o gateway de contenção nunca faz parte dos alvos.
- Acesso só em `READY`/`ACTIVE`, depois dos gates; `UNKNOWN` bloqueia como `FAIL`.
- `destroy` remove por propriedade (tag `run-<id>`), nunca por prefixo de nome.
- Segredos de infraestrutura são gerados por run, independentes da seed, e nunca são logados.
- O adaptador MCP (`src/adlab/assistant/`) é somente leitura por padrão e não ganha execução de
  shell, acesso arbitrário a arquivos nem ferramentas de exploração (ADR-0017 e ADR-0018).
- O avaliador de IA (`adlab review`) só roda depois de `FINISHED`, com identidade própria; os
  fatos medidos pelo laboratório prevalecem sobre a nota dele (ADR-0022).

## Trabalhando no repositório

```bash
make setup      # venv + CLI em modo dev + hooks de pre-commit
make format     # corrige o que for automático e formata (nunca formate à mão)
make lint       # ruff estrito, mypy --strict, contratos de arquitetura, yamllint, ansible-lint
make validate   # adlab validate: manifestos contra o JSON Schema
make test       # pytest com cobertura mínima de 90%
```

- Decisão de arquitetura nova vira ADR em `docs/adr/`; mudanças notáveis entram no
  `CHANGELOG.md` (seção Unreleased). Roadmap em `docs/roadmap.md`; plano em `docs/planning/`.
- Conventional Commits, um PR por tarefa, CI verde antes do merge.

## Como escrever código

Guia completo, com o porquê e exemplos: [`docs/engineering/coding-standards.md`](docs/engineering/coding-standards.md).
O que a CI verifica não precisa de lembrete; o resto depende de você.

**Arquitetura (a CI verifica com import-linter)**
1. Camadas: `cli`/`tui`/`assistant` → `service` → adaptadores (`providers`, `networking`,
   `discovery`, `telemetry`) → domínio (`engine`, `validation`, `preflight`, `scoring`) →
   `models`. Uma camada nunca importa outra acima dela.
2. A interface só lê entrada, chama `adlab.service` e renderiza. Regra de negócio fica no
   domínio; `subprocess`, rede e HTTP só nos adaptadores.
3. O domínio recebe dados e caminhos por argumento e pede infraestrutura por `Protocol`,
   injetado pelo serviço.

**Código**
4. Responsabilidade única: se a descrição de uma função precisa de "e", são duas funções.
   Limites (a CI verifica): complexidade ≤ 10, até 5 parâmetros, ~30 linhas como meta.
5. Código, nomes, comentários e docstrings em inglês; documentação do projeto em português.
6. Nomes: verbos fixos (`load_`, `parse_`, `find_` devolve `None`, `get_` levanta erro,
   `list_`, `build_`, `render_`, `validate_`, `check_`, `is_`/`has_`/`can_`) e o glossário do
   guia: `run`, `family`, `scenario_id`, `variant`, `gate`/`check`/`verdict`, `engagement`,
   `facts`. Nunca sinônimos (`lab`, `instance`, `exercise`).
7. Docstring Google (`Args`, `Returns`, `Raises`) em todo módulo, classe e função públicos.
8. Comentário explica o **porquê** (decisão, invariante, pegadinha, ADR), nunca repete o
   código. Em código de segurança e contenção, cite a ADR ou o gate.
9. Tipos completos (`mypy --strict`); dado externo validado com Pydantic na entrada; conjuntos
   fechados são `Enum`; nada de números mágicos.
10. Erros: subclasses de `AdlabError` com `raise ... from exc`; nunca `except Exception`;
    nunca segredo em log, exceção ou fixture.

**Testes**
11. Todo comportamento novo vem com teste; bug começa por um teste que falha. Sem rede nos
    testes unitários. Nunca enfraqueça ou apague um teste para fazê-lo passar.

**Como trabalhar**
12. Faça só o que a tarefa pede; refatoração fora do escopo vira outra issue.
13. Leia o código vizinho e siga o padrão existente antes de escrever.
14. Não invente API: confira a documentação da versão fixada. Dependência nova só perguntando.
15. Na dúvida sobre a tarefa, pergunte em vez de supor.
16. Exceção a uma regra só no ponto exato e com o motivo (`# noqa: S105  # verdict label`).
17. Antes de dizer que terminou: `make lint validate test` passando, com a saída mostrada.
