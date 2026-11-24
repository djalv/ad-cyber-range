# ADR 0009 — Instalador Python com CLI/TUI

- **Status:** Aceito
- **Data:** 2026-11-23
- **Decisores:** Mantenedor da plataforma

## Contexto

O operador não deve memorizar a ordem de dezenas de playbooks e comandos; o instalador deve ser acessível a quem não tem experiência com hipervisores.

## Decisão

A plataforma é uma aplicação **Python**: **Typer** (CLI), **Textual** (TUI), **Rich** (logs/tabelas), **Pydantic** (modelos), **Jinja2** (artefatos), **Ansible Runner** (execução). A TUI chama a mesma interface de aplicação que a CLI; não é um app web exposto na rede do exercício.

## Consequências

- (+) Interface única e testável; versões de dependências fixadas em lock.
- (−) Acopla o projeto ao ecossistema Python (aceitável).
