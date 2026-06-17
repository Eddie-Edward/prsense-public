# PRSense developer & verification shortcuts.
#
# Two ways to run the checks:
#   - Local (fast):   requires backend/.venv (run `make setup`) and frontend deps.
#                     Activate the venv first, or the tools must be on PATH.
#   - Docker:         `make docker-verify` builds the dev image / node container
#                     and runs everything in containers (no local toolchain needed).
#
# On Windows without `make`, use the PowerShell equivalents:
#   pwsh ./scripts/setup.ps1      (or:  powershell -File scripts/setup.ps1)
#   pwsh ./scripts/verify.ps1

.PHONY: help setup test lint type build verify \
        up down clean docker-test docker-verify

help:
	@echo "PRSense make targets:"
	@echo "  setup         - create backend venv + install dev deps + npm install"
	@echo "  test          - backend tests (pytest)"
	@echo "  lint          - backend lint + types (ruff + mypy)"
	@echo "  build         - frontend typecheck + production build"
	@echo "  verify        - lint + test + build (full local verification)"
	@echo "  up / down     - docker compose up --build / down -v"
	@echo "  docker-test   - run backend tests inside the dev container"
	@echo "  docker-verify - run backend + frontend checks inside containers"

# --- Local verification (assumes venv active / tools on PATH) ---

setup:
	cd backend && python -m venv .venv
	cd backend && . .venv/bin/activate && pip install -r requirements-dev.txt
	cd frontend && npm install

test:
	cd backend && pytest

lint:
	cd backend && ruff check app && mypy app

type:
	cd backend && mypy app

build:
	cd frontend && npm run build

verify: lint test build
	@echo "✓ Local verification complete."

# --- Docker-based verification (no local toolchain required) ---

docker-test:
	docker compose --profile dev run --rm backend-dev pytest

docker-verify:
	docker compose --profile dev run --rm backend-dev sh -c "ruff check app && mypy app && pytest"
	docker compose --profile dev run --rm frontend-dev sh -c "npm ci && npm run typecheck && npm run build"
	@echo "✓ Docker verification complete."

# --- App lifecycle ---

up:
	docker compose up --build

down:
	docker compose down -v

clean:
	docker compose down -v --remove-orphans


