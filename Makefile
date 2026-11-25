.DEFAULT_GOAL := help
SHELL := /bin/bash
PY ?= python3
VENV := .venv
BIN := $(VENV)/bin

.PHONY: help
help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-14s\033[0m %s\n", $$1, $$2}'

$(VENV): pyproject.toml ## Create the virtualenv
	$(PY) -m venv $(VENV)
	$(BIN)/pip install --upgrade pip

.PHONY: setup
setup: $(VENV) ## Install the CLI in editable mode plus the pre-commit hooks
	$(BIN)/pip install -e ".[dev,tui,runner]"
	$(BIN)/pre-commit install

.PHONY: validate
validate: $(VENV) ## Validate every scenario manifest against the JSON Schema
	$(BIN)/adlab validate

.PHONY: test
test: $(VENV) ## Run the tests with coverage (fails below 90%)
	$(BIN)/pytest --cov=adlab --cov-report=term-missing

# Optional tools are skipped with a notice when missing locally; when present, their failure
# fails the target (if/else, never `cmd && lint || echo`, which swallows failures). CI runs all.
.PHONY: lint
lint: $(VENV) ## Full lint: ruff, mypy, architecture contracts, YAML and IaC
	$(BIN)/ruff check src tests
	$(BIN)/ruff format --check src tests
	$(BIN)/mypy
	$(BIN)/lint-imports
	$(BIN)/yamllint -c .yamllint .
	@if command -v ansible-lint >/dev/null 2>&1; then ansible-lint; \
		else echo "ansible-lint not installed, skipping (CI runs it)"; fi
	@if command -v terraform >/dev/null 2>&1; then terraform -chdir=terraform fmt -check -recursive; \
		else echo "terraform not installed, skipping (CI runs it)"; fi

.PHONY: format
format: $(VENV) ## Apply automatic fixes and format the Python code
	$(BIN)/ruff check --fix src tests
	$(BIN)/ruff format src tests

.PHONY: catalog
catalog: $(VENV) ## Print the scenario catalog
	$(BIN)/adlab catalog

.PHONY: clean
clean: ## Remove build artifacts and caches
	rm -rf $(VENV) build dist *.egg-info .pytest_cache .ruff_cache .mypy_cache htmlcov .coverage
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
