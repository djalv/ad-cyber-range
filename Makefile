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
	$(BIN)/pip install -e ".[dev,tui,runner,tools]"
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
	$(BIN)/ruff check src tests tools
	$(BIN)/ruff format --check src tests tools
	$(BIN)/mypy
	$(BIN)/lint-imports
	$(BIN)/yamllint -c .yamllint .
	@if command -v ansible-lint >/dev/null 2>&1; then ANSIBLE_ROLES_PATH=ansible/roles ansible-lint; \
		else echo "ansible-lint not installed, skipping (CI runs it)"; fi
	@if command -v terraform >/dev/null 2>&1; then terraform -chdir=terraform fmt -check -recursive; \
		else echo "terraform not installed, skipping (CI runs it)"; fi

.PHONY: format
format: $(VENV) ## Apply automatic fixes and format the Python code
	$(BIN)/ruff check --fix src tests tools
	$(BIN)/ruff format src tests tools

.PHONY: plan
plan: $(VENV) ## Regenerate the planning workbook (PROGRESS=1 copies status from the project)
	$(BIN)/python -m tools.planning workbook $(if $(PROGRESS),--progress,)

.PHONY: plan-sync
plan-sync: $(VENV) ## Show plan issues that drifted from plan.py (APPLY=1 updates them)
	$(BIN)/python -m tools.planning sync $(if $(APPLY),--apply,)

.PHONY: spec
spec: $(VENV) ## Rebuild the specification PDF (needs the Liberation fonts)
	$(BIN)/python -m tools.spec.build

.PHONY: textbook
textbook: $(VENV) ## Rebuild the AD-01 study text PDF (needs Chromium on PATH)
	$(BIN)/python -m tools.textbook.build

.PHONY: catalog
catalog: $(VENV) ## Print the scenario catalog
	$(BIN)/adlab catalog

.PHONY: lab-up
lab-up: ## Bridge: provision + configure a scenario (SCENARIO=AD-01 [VARIANT=default]); run on the controller
	scripts/lab.sh up "$(SCENARIO)" "$(VARIANT)"

.PHONY: lab-down
lab-down: ## Bridge: destroy a scenario's run (SCENARIO=AD-01); run on the controller
	scripts/lab.sh down "$(SCENARIO)"

.PHONY: clean
clean: ## Remove build artifacts and caches
	rm -rf $(VENV) build dist *.egg-info .pytest_cache .ruff_cache .mypy_cache htmlcov .coverage
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
