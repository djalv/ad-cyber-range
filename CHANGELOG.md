# Changelog

Todas as mudanças notáveis deste projeto são documentadas aqui.

O formato segue [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) e o projeto adota
[Versionamento Semântico](https://semver.org/lang/pt-BR/).

## [Unreleased]

### Added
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
