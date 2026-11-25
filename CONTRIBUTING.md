# Contribuindo

Obrigado por contribuir com o **AD Cyber Range**. O projeto adota entregas incrementais e
**pull requests pequenos** com revisão independente.

## Fluxo de trabalho

1. Abra (ou pegue) uma issue descrevendo o que será feito.
2. Crie um branch a partir de `main`: `git switch -c feat/<curto-descritivo>`.
3. Faça commits pequenos no estilo [Conventional Commits](https://www.conventionalcommits.org/)
   (`feat:`, `fix:`, `docs:`, `refactor:`, `test:`, `chore:`, `ci:`).
4. Garanta CI verde: `make lint && make validate && make test`.
5. Abra um PR usando o template; descreva contexto, decisão e como foi verificado.
6. Toda mudança passa por **duas revisões**:
   - **Segurança / isolamento** — a mudança preserva os gates de contenção?
   - **Qualidade pedagógica** — para cenários: as invariantes da família continuam válidas?

## Setup de desenvolvimento

```bash
make setup          # cria venv, instala a CLI em modo dev e os hooks de pre-commit
make lint           # ruff, yamllint, ansible-lint, terraform fmt -check, markdownlint
make validate       # valida todos os manifestos contra schemas/scenario.schema.json
make test           # pytest
```

Requisitos: Python ≥ 3.11, e (para validar IaC localmente) `terraform`, `ansible-lint`,
`packer`. A maioria das verificações roda também na CI, então um PR sem essas ferramentas
locais ainda é revisável.

## Padrões

- **Código**: siga [`docs/engineering/coding-standards.md`](./docs/engineering/coding-standards.md)
  (camadas, nomes, docstrings Google, comentários, tipos, erros, testes). A CI reprova ruff
  estrito, `mypy --strict`, contratos de arquitetura, cobertura abaixo de 90%, ansible-lint
  (perfil production), ShellCheck e PSScriptAnalyzer.
- **IaC**: Terraform `fmt` + `validate` com a estrutura padrão de módulo; Ansible idempotente;
  versões de providers, collections e imagens **fixadas**.
- **Cenários**: todo manifesto valida contra o JSON Schema e passa pelos gates G0–G6. Novos
  cenários entram como `status: experimental` até terem piloto humano.
- **Docs**: toda decisão de arquitetura vira um [ADR](./docs/adr/) curto.

## Roles de cenário e assistentes de IA

Configurações fracas intencionais só podem existir em `ansible/roles/scenario_*`, cada uma com
`README.md`, variante endurecida e gate G5. Os roles reutilizáveis e todo o plano de controle são
seguros por padrão. A convenção completa, que também orienta assistentes de IA e ferramentas de
análise, está em [AGENTS.md](./AGENTS.md).

## Propondo um novo cenário

1. Use o template de issue **“Scenario proposal”**.
2. Adicione um diretório `scenarios/AD-XX-<codinome>/` com `manifest.yaml` (veja
   [`scenarios/_template/`](./scenarios/_template/)) e um `briefing.md` público.
3. O **manifesto privado do instrutor** (rubrica, gabarito, seed reveladora) **não** entra no
   repositório público — veja [`docs/evaluation.md`](./docs/evaluation.md).
4. Registre a família em [`scenarios/catalog.yaml`](./scenarios/catalog.yaml) e
   [`docs/catalog.md`](./docs/catalog.md).

## O que **não** enviar

- Segredos, state do Terraform, perfis de VPN emitidos, inventários com senhas, `*.tfvars`.
- ISOs, imagens de Windows ou chaves de licença.
- Evidências de exercícios reais em issues/PRs públicos.
- Conteúdo privado de exames de certificação.

Veja a [Política de Segurança](./SECURITY.md) e o [Código de Conduta](./CODE_OF_CONDUCT.md).
