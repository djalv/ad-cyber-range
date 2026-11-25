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
	$(BIN)/adlab validate

.PHONY: test
test: $(VENV) ## Testes com cobertura (falha abaixo de 90%)
	$(BIN)/pytest --cov=adlab --cov-report=term-missing

# Ferramentas opcionais localmente são puladas com aviso; quando presentes, uma falha delas
# derruba o alvo (if/else, nunca `cmd && lint || echo`, que engoliria a falha). A CI roda todas.
.PHONY: lint
lint: $(VENV) ## Lint completo: ruff, mypy, contratos de arquitetura, YAML e IaC
	$(BIN)/ruff check src tests
	$(BIN)/ruff format --check src tests
	$(BIN)/mypy
	$(BIN)/lint-imports
	$(BIN)/yamllint -c .yamllint .
	@if command -v ansible-lint >/dev/null 2>&1; then ansible-lint; \
		else echo "ansible-lint ausente — pulando (a CI roda)"; fi
	@if command -v terraform >/dev/null 2>&1; then terraform -chdir=terraform fmt -check -recursive; \
		else echo "terraform ausente — pulando (a CI roda)"; fi

.PHONY: format
format: $(VENV) ## Corrige o que for automático e formata o código Python
	$(BIN)/ruff check --fix src tests
	$(BIN)/ruff format src tests

.PHONY: catalog
catalog: $(VENV) ## Imprime o catálogo de cenários
	$(BIN)/adlab catalog

.PHONY: clean
clean: ## Remove artefatos de build e caches
	rm -rf $(VENV) build dist *.egg-info .pytest_cache .ruff_cache .mypy_cache htmlcov .coverage
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
