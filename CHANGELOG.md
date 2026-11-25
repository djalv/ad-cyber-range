# Changelog

Todas as mudanças notáveis deste projeto são documentadas aqui.

O formato segue [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) e o projeto adota
[Versionamento Semântico](https://semver.org/lang/pt-BR/).

## [Unreleased]

### Added
- ADR-0021 (Modo Engajamento: contrato por run, fim explícito, evidências verificáveis sem
  flags, reteste) e ADR-0022 (avaliador de IA pós-engajamento, consultivo).
- Comandos de interface `adlab finish`, `adlab retest` e `adlab review` (stubs).
- Especificação técnica v1.1 com o capítulo 15 e plano diário atualizado (`docs/planning/`).
- `AGENTS.md`, `CLAUDE.md` e instruções do Copilot com o contexto do projeto.
- Padrões de engenharia (`docs/engineering/coding-standards.md`) e a seção "Como escrever
  código" no `AGENTS.md`, para pessoas e agentes de IA.
- Camada de serviço de aplicação (`adlab.service`) e comando `adlab validate`.
- Quality gate estrito na CI: ruff com conjunto amplo e explícito de regras (docstrings Google,
  nomes, complexidade, segurança), `mypy --strict`, contratos de arquitetura (import-linter),
  cobertura mínima de 90%, ansible-lint no perfil production, ShellCheck e PSScriptAnalyzer.

### Changed
- CLI passa a chamar só o serviço; o domínio não imprime nem lê caminhos globais.
- Catálogo validado por modelo Pydantic (`Family`, `Catalog`); valores fechados viraram `Enum`.
- Módulos Terraform na estrutura padrão (`main`/`variables`/`outputs`/`versions`); o
  `.terraform.lock.hcl` das stacks passa a ser versionado.
- Ferramentas de qualidade com versão fixada (ruff, mypy, import-linter, yamllint).

### Fixed
- `make lint` engolia falhas do yamllint/ansible-lint/terraform (`cmd && lint || echo`).

### Removed
- `python -m adlab.validation.manifest_check` (substituído por `adlab validate`).
- `terraform/versions.tf` (declarava providers que nenhum módulo usa).
- Scaffolding inicial do repositório (marco **M0 — Fundação**).
- Esqueleto da CLI `adlab` (Typer) com a superfície de comandos da especificação.
- Contratos declarativos: `schemas/scenario.schema.json` e `schemas/installation.schema.json`.
- Modelos Pydantic dos manifestos de cenário e validador executável.
- Índice do catálogo com as 32 famílias (`scenarios/catalog.yaml`) e manifestos de exemplo
  AD-01 (Cerberus) e AD-03 (Echo).
- Configuração de referência de OPNsense + WireGuard (stubs documentados).
- Módulos Terraform e templates Packer de referência (stubs documentados).
- 18 ADRs iniciais (001–018) e documentação de arquitetura, gates, avaliação, roadmap.
- DevOps: CI (lint, schema-validate, testes), IaC validate, pre-commit, Dependabot,
  templates de issue/PR, CODEOWNERS, SECURITY, CONTRIBUTING, Code of Conduct.

[Unreleased]: https://github.com/djalv/ad-cyber-range/commits/main
