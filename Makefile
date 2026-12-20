# Same target names in every repo of the workspace. `make check` is what CI runs.
.PHONY: help setup fmt lint type arch test test-all security check evals run docker-build

help: ## list targets
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-12s %s\n", $$1, $$2}'

setup: ## create the environment and install git hooks
	uv sync --all-groups
	uv run pre-commit install --hook-type pre-commit --hook-type commit-msg

fmt: ## format and auto-fix
	uv run ruff format .
	uv run ruff check --fix .

lint: ## lint and format check
	uv run ruff check .
	uv run ruff format --check .

type: ## strict type check
	uv run mypy

arch: ## hexagonal boundary check
	uv run lint-imports

test: ## fast tests (no docker)
	uv run pytest -m "not integration and not evals"

test-all: ## all tests including Testcontainers integration
	uv run pytest -m "not evals"

security: ## bandit, pip-audit, gitleaks, trivy
	uv run bandit -c pyproject.toml -q -r src
	uv export --frozen --no-dev --no-emit-project --format requirements-txt -o requirements-lock.txt
	uv run pip-audit -r requirements-lock.txt --strict
	gitleaks detect --source . --redact
	trivy fs --severity HIGH,CRITICAL --exit-code 1 .

check: lint type arch test security ## everything CI runs

db-up: ## start the local pgvector database (compose.yaml, port 5440)
	docker compose up -d db

db-down: ## stop the local database (data kept in the volume)
	docker compose down

crawl: ## fetch the allow-listed pages, snapshot and index them
	uv run navigator init-db
	uv run navigator crawl

evals: ## retrieval evaluation against the configured store; prints a docs/experiments.md row
	uv run navigator evaluate

run: ## local API and demo page on http://127.0.0.1:8000
	uv run navigator serve

docker-build: ## build the image
	docker build -t navigator:dev .
