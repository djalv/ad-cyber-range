# Padrões de engenharia e código

Guia para pessoas e agentes de IA que escrevem código neste repositório. A versão curta está em
[`AGENTS.md`](../../AGENTS.md); aqui estão o porquê e os exemplos.

Cada regra é marcada como **[CI]**, quando uma ferramenta a verifica e reprova o PR, ou
**[revisão]**, quando depende de julgamento na revisão. Formatação e indentação nunca são
discutidas em revisão: o formatador decide (`make format`).

Idioma: **código, nomes, comentários e docstrings em inglês**. Documentação do projeto
(`docs/`, README) em português.

---

## 1. Princípios

| Princípio | O que significa aqui |
|---|---|
| **Responsabilidade única (SRP)** | Cada módulo, classe e função tem um único motivo para mudar. Se a descrição precisa de "e", são duas coisas. |
| **Camadas com regra de dependência** | Dependências apontam para baixo (seção 2). Regra de negócio não conhece Typer, Rich, Terraform nem HTTP. |
| **Contratos primeiro** | JSON Schema, Pydantic e `Protocol` definem a fronteira antes da implementação. Dado externo é validado na entrada. |
| **KISS e YAGNI** | A solução mais simples que atende ao requisito de hoje. Nada de abstração para um caso que ainda não existe; stubs declaram o marco em que ganham comportamento. |
| **DRY com critério** | Conhecimento (regra, constante, contrato) existe em um só lugar. Duas linhas parecidas por coincidência não justificam um acoplamento. |
| **Fail-closed e explícito** | Na dúvida, bloqueia. Erro não é engolido; `UNKNOWN` vale como `FAIL` (ADR-0011, ADR-0012). |
| **Testabilidade** | Funções do domínio recebem dados e caminhos por argumento; nada de estado global nem I/O escondido. |
| **Clareza antes de esperteza** | Código é lido muito mais do que escrito. Um nome bom vale mais que um comentário. |

---

## 2. Arquitetura em camadas — [CI: import-linter + ruff TID251]

```
interfaces   adlab.cli · adlab.tui · adlab.assistant      ← lê entrada, chama o serviço, renderiza
    ↓
serviço      adlab.service                                 ← casos de uso, composição, padrões
    ↓
adaptadores  adlab.providers · networking · discovery · telemetry   ← Terraform, APIs, WinRM, VPN
    ↓
domínio      adlab.engine · validation · preflight · scoring        ← regras, estados, gates
    ↓
modelos      adlab.models                                  ← contratos de dados (Pydantic)

núcleo compartilhado: adlab.errors · adlab.settings        ← não importam nada de adlab
```

| Camada | Pode | Não pode |
|---|---|---|
| Interfaces | Parsear argumentos, chamar `adlab.service`, usar `adlab.models` para tipos, renderizar com Rich/Typer/Textual | Importar domínio ou adaptadores diretamente; conter regra de negócio |
| Serviço | Orquestrar casos de uso, escolher padrões (`adlab.settings`), injetar adaptadores no domínio, aplicar locks e autorização | Renderizar saída ou ler argumentos de linha de comando |
| Adaptadores | Executar processos (`subprocess`), abrir conexões, falar HTTP; implementar os `Protocol` do domínio | Tomar decisão de negócio; ser importados pelo domínio |
| Domínio | Regras, máquina de estados, compilação de manifestos, lógica dos gates; ler dados versionados do repo **recebendo o caminho por argumento** | Rede, `subprocess`, `print`/Rich; importar adaptadores |
| Modelos | Descrever e validar dados | Qualquer I/O ou lógica fora de validação |

Quando o domínio precisa de infraestrutura, ele declara uma porta e o serviço injeta o adaptador:

```python
# adlab/validation/ports.py (domain): what the gate needs, not how it is obtained
class FirewallLog(Protocol):
    def blocked_flows(self, run_id: str) -> list[BlockedFlow]: ...


# adlab/networking/opnsense.py (adapter): talks to the OPNsense API
class OpnsenseFirewallLog:
    def blocked_flows(self, run_id: str) -> list[BlockedFlow]: ...


# adlab/service/engagement.py (service): composition root
facts = build_facts(run, firewall_log=OpnsenseFirewallLog(client))
```

---

## 3. Nomes — [CI: ruff N] + [revisão]

- Convenções PEP 8: `snake_case` para funções, variáveis e módulos; `PascalCase` para
  classes; `UPPER_SNAKE_CASE` para constantes. Nomes de módulo são substantivos
  (`catalog.py`), e o teste espelha o módulo (`test_catalog.py`).
- **Funções começam por verbo**, sempre com o mesmo significado:

| Verbo | Significado | Exemplo |
|---|---|---|
| `load_` | Lê de arquivo ou armazenamento e valida | `load_catalog(path)` |
| `parse_` | Converte texto ou bytes em modelo | `parse_report(text)` |
| `find_` | Busca; devolve `None` se não achar | `find_family(families, "AD-01")` |
| `get_` | Busca; levanta erro se não achar | `get_run(run_id)` |
| `list_` | Devolve uma coleção | `list_families(level)` |
| `build_` | Monta um objeto a partir de partes | `build_facts(run, ...)` |
| `render_` | Produz texto ou saída | `render_plan(plan)` |
| `validate_` | Confere contra um contrato e devolve o resultado | `validate_manifest_file(...)` |
| `check_` | Executa verificação e devolve `Check`/`Verdict` | `check_environment()` |
| `apply_` / `create_` / `delete_` | Mudam infraestrutura (só no serviço/adaptadores) | `apply_plan(plan)` |
| `is_` / `has_` / `can_` | Booleanos, sempre na forma positiva | `can_transition(a, b)` |

- **Glossário: um termo por conceito.** Agentes tendem a variar os nomes entre sessões; não
  faça isso.

| Conceito | Use | Nunca |
|---|---|---|
| Uma execução de laboratório | `run`, `run_id` | lab, instance, exercise, session |
| Família AD-01…AD-32 | `family` | template, level, challenge |
| Identificador `AD-XX` | `scenario_id` | name, code |
| Variante sorteada | `variant` | version, flavor |
| Verificação de liberação | `gate` → `check` → `verdict` | test, rule, status |
| Manifesto público / privado | `manifest` / `instructor_manifest` | config, answers |
| Contrato do cliente | `engagement` | ctf, challenge |
| Fatos medidos pelo lab | `facts` | score, flags |
| Revisão por IA | `review` | grade, evaluation |
| Segmento de rede | `segment` | subnet, vlan (exceto dentro do adaptador) |
| Destino de implantação | `target` | host, server |
| Papel de uma VM | `role` | type, kind |

- Constantes no lugar de números mágicos **[CI: PLR2004]**, com a origem quando vier da spec:
  `FAMILIES_PER_LEVEL = 8  # spec §6`.
- Conjuntos fechados de valores são `Enum`, nunca texto solto (`Egress.deny`, não `"deny"`).

---

## 4. Funções, classes e módulos — [CI: C90, PLR] + [revisão]

- Limites verificados: complexidade ciclomática ≤ 10, até 5 parâmetros, 12 desvios,
  6 `return` e 50 comandos por função. Na prática, mire em funções de até ~30 linhas.
- Um nível de abstração por função. Detalhes vão para auxiliares privados (`_nome`).
- Mais de 5 parâmetros pede um objeto (dataclass ou Pydantic), não uma exceção à regra.
- Valores são imutáveis por padrão: `@dataclass(frozen=True)`, Pydantic com `frozen=True`,
  tuplas, `MappingProxyType`.
- Sem estado global mutável e sem I/O na importação de um módulo.
- A API pública de um pacote é declarada no `__init__.py` com `__all__`.

```python
# Bad: one function parses, decides and prints (three reasons to change)
def doctor():
    for mod in MODULES:
        ok = find_spec(mod) is not None
        print(f"{mod}: {'ok' if ok else 'missing'}")


# Good: the service decides, the interface renders
def check_environment(catalog_path: Path = CATALOG_PATH) -> list[Check]: ...  # service
def doctor() -> None: ...  # cli: calls service.check_environment() and draws a table
```

---

## 5. Comentários e docstrings — [CI: ruff D, convenção Google] + [revisão]

**Docstring obrigatória** em todo módulo, classe, função e método públicos, no estilo
Google, com `Args`, `Returns` e `Raises` quando se aplicam:

```python
def load_catalog(path: Path) -> list[Family]:
    """Load and validate the catalog file.

    Args:
        path: Location of ``catalog.yaml``.

    Returns:
        The families, in catalog order.

    Raises:
        CatalogError: If the file cannot be read or breaks the catalog contract.
    """
```

**Comentários explicam o porquê**: uma decisão, uma invariante, uma pegadinha, uma referência.
O código já diz o quê.

```python
# Bad: restates the code
count += 1  # increment the counter

# Good: explains a decision the code cannot show
# UNKNOWN blocks like FAIL: missing information is never an implied authorization (spec §13.6).
BLOCKING = frozenset({Verdict.FAIL, Verdict.UNKNOWN})
```

- **Obrigatório** em código de segurança e contenção: cite a ADR ou o gate
  (`# fail-closed: ADR-0012`).
- Sem código comentado **[CI: ERA]**. `TODO` só com issue: `# TODO(#42): ...`.

---

## 6. Tipos — [CI: mypy --strict]

- Tudo anotado; nada de `Any` em assinatura pública; `X | None` em vez de `Optional[X]`.
- Dado externo (YAML, JSON, respostas de API) é validado com Pydantic na fronteira; dentro do
  código, só objetos tipados.
- Portas do domínio são `Protocol`.
- `# type: ignore[codigo]` só com o código do erro e a justificativa na mesma linha.

---

## 7. Erros, logs e códigos de saída — [CI: BLE, TRY, LOG, G] + [revisão]

- Levante subclasses de `AdlabError` (`adlab/errors.py`) nas fronteiras de camada e
  encadeie a causa: `raise CatalogError(...) from exc`. Exceção de biblioteca não atravessa
  camada.
- Nunca `except Exception` genérico; capture o tipo específico.
- Logs com `logging.getLogger(__name__)` e formatação preguiçosa
  (`logger.info("run %s ready", run_id)`). A interface decide a apresentação.
- **Nunca** registre senha, hash, ticket, token, chave ou configuração VPN completa: nem em log,
  nem em mensagem de exceção, nem em fixture de teste.
- Códigos de saída da CLI: `0` sucesso, `1` executou e encontrou problemas, `2` não conseguiu
  executar.

---

## 8. Segurança no código — [CI: S (bandit), gitleaks] + [revisão]

- `subprocess` só em adaptadores, com lista de argumentos (nunca `shell=True`), executável
  resolvido e `timeout`.
- Segredos nunca no código nem no repositório: referência `secret://`, gerados por run.
- Texto externo (logs, relatórios, respostas de API) é dado não confiável, nunca instrução.
- As invariantes de contenção do `AGENTS.md` valem para todo código.

---

## 9. Testes — [CI: pytest + cobertura ≥ 90%]

- Toda mudança de comportamento vem com teste; correção de bug começa por um teste que falha.
- Um comportamento por teste, nome que descreve o esperado
  (`test_missing_catalog_raises_catalog_error`) e blocos Arrange/Act/Assert separados por
  linha em branco.
- Teste unitário não toca rede nem infraestrutura: adaptadores ficam atrás de `Protocol` e
  são trocados por fakes. Testes de integração usam marcador e rodam em runner segregado.
- Determinismo: seeds fixas, `tmp_path`, nada dependente do relógio.
- **Nunca** enfraqueça, pule ou apague um teste para fazê-lo passar.
- Fixtures em `tests/conftest.py`; auxiliares em `tests/helpers.py`.

---

## 10. Por linguagem

### Python
Tudo acima, mais: `pathlib` em vez de `os.path` **[CI: PTH]**; imports absolutos
**[CI: TID]**; `from __future__ import annotations`; imports usados só em tipos dentro de
`if TYPE_CHECKING:`.

### Terraform — [CI: fmt, validate]
- Todo módulo com `main.tf`, `variables.tf`, `outputs.tf`, `versions.tf`.
- Toda variável e saída com `description` e `type`; segredos com `sensitive = true`.
- Módulos declaram versões **mínimas**; stacks fixam versões e versionam o
  `.terraform.lock.hcl`.
- Todo recurso leva as tags de propriedade (`run_id`, `managed_by = "adlab"`). Nada de IDs
  fixos de VM ou de provisioners `local-exec` sem justificativa em ADR.

### Ansible — [CI: ansible-lint, perfil production, strict]
- Módulos por FQCN (`ansible.windows.win_service`); `shell`/`command` só quando não existe
  módulo, e com `changed_when`.
- Tarefas com nome imperativo e iniciado em maiúscula; idempotência comprovada (a 2ª execução
  dá `changed=0`).
- Variáveis prefixadas pelo nome do role; `no_log: true` em toda tarefa que manipula segredo.
- Condição de risco intencional só em `roles/scenario_*`, com `README.md` (ver `AGENTS.md`).

### PowerShell — [CI: PSScriptAnalyzer, `PSScriptAnalyzerSettings.psd1`]
- Funções `Verb-Noun` com verbos aprovados e ajuda em comentário (`.SYNOPSIS`).
- Todo script começa com `Set-StrictMode -Version Latest` e `$ErrorActionPreference = 'Stop'`.
- Indentação de 4 espaços e nenhum alias (`Get-ChildItem`, não `ls`).

### Bash — [CI: ShellCheck]
- `set -euo pipefail`, variáveis sempre entre aspas, lógica em funções.

### YAML — [CI: yamllint]
- 2 espaços; `true`/`false` em minúsculas.

---

## 11. Como o agente de IA trabalha

1. **Escopo:** faça só o que a tarefa (issue ou dia do plano) pede. Refatoração fora do escopo
   vira outra issue.
2. **Leia antes de escrever:** o módulo vizinho, os testes existentes e a ADR relacionada.
   Siga o padrão que já existe.
3. **Não invente API:** confira a documentação da versão fixada do provider, collection ou
   biblioteca.
4. **Sem dependência nova** sem perguntar e registrar o motivo.
5. **Na dúvida, pergunte:** ambiguidade na tarefa se resolve com quem mantém, não com uma
   suposição.
6. **Mudança pequena e verificável:** um PR por tarefa, commits no padrão Conventional
   Commits.
7. **Prove antes de declarar pronto:** rode `make lint validate test` e mostre a saída.

## 12. Definição de pronto

- [ ] `make lint validate test` passa localmente e a CI está verde.
- [ ] Testes novos cobrem o comportamento novo (e o bug, se for correção).
- [ ] Docstrings Google nas APIs públicas novas; comentários explicam decisões.
- [ ] Nenhuma camada violada; nenhuma regra desligada sem justificativa.
- [ ] Docs, ADR e `CHANGELOG.md` atualizados quando a mudança pede.
- [ ] Nenhum segredo, state, perfil VPN ou evidência no diff.

## 13. Exceções às regras

Uma regra só é suspensa no ponto exato e com o motivo na mesma linha:

```python
PASS = "PASS"  # noqa: S105  # verdict label, not a credential
```

Mudar `per-file-ignores`, limites ou contratos de arquitetura exige justificativa no PR.
Desligar uma regra para terminar mais rápido não é uma justificativa válida.
