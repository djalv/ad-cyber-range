.DEFAULT_GOAL := help
SHELL := /bin/bash
PY ?= python3
VENV := .venv
BIN := $(VENV)/bin

.PHONY: help
help: ## Mostra esta ajuda
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-14s\033[0m %s\n", $$1, $$2}'

$(VENV): pyproject.toml ## Cria o virtualenv
	$(PY) -m venv $(VENV)
	$(BIN)/pip install --upgrade pip

.PHONY: setup
setup: $(VENV) ## Instala a CLI em modo dev + hooks de pre-commit
	$(BIN)/pip install -e ".[dev,tui,runner]"
	$(BIN)/pre-commit install

.PHONY: validate
validate: $(VENV) ## Valida todos os manifestos de cenário contra o JSON Schema
	$(BIN)/python -m adlab.validation.manifest_check scenarios/

.PHONY: test
test: $(VENV) ## Roda os testes unitários
	$(BIN)/pytest

.PHONY: cov
cov: $(VENV) ## Testes com cobertura
	$(BIN)/pytest --cov=adlab --cov-report=term-missing

.PHONY: lint
lint: $(VENV) ## Lint de Python, YAML e IaC (o que estiver instalado)
	$(BIN)/ruff check src tests
	$(BIN)/ruff format --check src tests
	@command -v yamllint >/dev/null 2>&1 && yamllint . || echo "yamllint ausente — pulando"
	@command -v ansible-lint >/dev/null 2>&1 && ansible-lint ansible/ || echo "ansible-lint ausente — pulando"
	@command -v terraform >/dev/null 2>&1 && terraform -chdir=terraform fmt -check -recursive || echo "terraform ausente — pulando"

.PHONY: format
format: $(VENV) ## Formata o código Python
	$(BIN)/ruff format src tests
	$(BIN)/ruff check --fix src tests

.PHONY: catalog
catalog: $(VENV) ## Imprime o catálogo de cenários
	$(BIN)/adlab catalog

.PHONY: clean
clean: ## Remove artefatos de build e caches
	rm -rf $(VENV) build dist *.egg-info .pytest_cache .ruff_cache .mypy_cache htmlcov .coverage
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
