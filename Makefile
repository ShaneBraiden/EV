# AXIOM-W Makefile
# Cross-platform: GNU make on macOS/Linux; on Windows use `make` from Git Bash
# or Make-for-Windows. Powershell-only users should run scripts/make_demo.ps1.

.DEFAULT_GOAL := help
SHELL := bash
.ONESHELL:
.SHELLFLAGS := -eu -o pipefail -c

# ---- detect OS for the demo entrypoint ----
ifeq ($(OS),Windows_NT)
	DEMO_SCRIPT := scripts/make_demo.ps1
	DEMO_RUNNER := powershell -ExecutionPolicy Bypass -File
else
	DEMO_SCRIPT := scripts/make_demo.sh
	DEMO_RUNNER := bash
endif

PYTHON       ?= python
UV           ?= uv
PNPM         ?= pnpm
GRADLE       ?= ./gradlew

.PHONY: help
help: ## Show this help
	@echo "AXIOM-W — make targets"
	@echo ""
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN{FS=":.*?## "}{printf "  \033[36m%-20s\033[0m %s\n", $$1, $$2}'

# ---------------------------------------------------------------------------
# Setup
# ---------------------------------------------------------------------------
.PHONY: install
install: install-python install-frontend ## Install Python and frontend deps

.PHONY: install-python
install-python: ## Install Python deps via uv
	$(UV) sync --all-extras

.PHONY: install-frontend
install-frontend: ## Install frontend deps via pnpm
	cd frontend && $(PNPM) install --frozen-lockfile

.PHONY: install-mobile
install-mobile: ## Resolve Gradle deps for mobile/
	cd mobile && $(GRADLE) help

# ---------------------------------------------------------------------------
# Demo
# ---------------------------------------------------------------------------
.PHONY: demo
demo: ## Bring up the full local demo stack (sim + backend + Supabase pointer)
	$(DEMO_RUNNER) $(DEMO_SCRIPT)

.PHONY: demo-docker
demo-docker: ## Bring up demo via docker compose
	docker compose -f infra/docker-compose.demo.yml up --build

.PHONY: demo-down
demo-down: ## Tear down the docker demo stack
	docker compose -f infra/docker-compose.demo.yml down -v

.PHONY: replay
replay: ## Generate the deterministic 90 s replay JSONL
	$(UV) run python -m axiom_w.cli.make_replay --cycle wltc --duration 90 \
		--out results/replay/wltc_90s.jsonl

.PHONY: dashboard
dashboard: ## Run the Streamlit engineering-view dashboard
	$(UV) run streamlit run axiom_w/dashboard/app.py

.PHONY: local
local: ## Fully-local demo: replay + FastAPI + Streamlit, one command
	$(UV) run python -m axiom_w.cli.local_demo

.PHONY: local-no-streamlit
local-no-streamlit: ## Local demo without the Streamlit dashboard
	$(UV) run python -m axiom_w.cli.local_demo --no-streamlit

.PHONY: local-health
local-health: ## Verify a running local stack (FastAPI + replay endpoint)
	bash scripts/local_health.sh

# ---------------------------------------------------------------------------
# Sim entrypoints
# ---------------------------------------------------------------------------
.PHONY: sim-wltc
sim-wltc: ## Run a single WLTC cycle through FASTSim and dump telemetry
	$(UV) run python -m axiom_w.cli.run_demo --cycle wltc --vehicle 2020_tesla_model_3

.PHONY: sim-mock
sim-mock: ## Run the sim with mocked outputs (no FASTSim required)
	$(UV) run python -m axiom_w.cli.run_demo --cycle wltc --vehicle 2020_tesla_model_3 --mock

# ---------------------------------------------------------------------------
# Backend
# ---------------------------------------------------------------------------
.PHONY: backend
backend: ## Run FastAPI dev server
	$(UV) run uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 --reload

# ---------------------------------------------------------------------------
# Frontend
# ---------------------------------------------------------------------------
.PHONY: frontend
frontend: ## Run frontend dev server
	cd frontend && $(PNPM) dev

.PHONY: frontend-build
frontend-build: ## Production-build the frontend
	cd frontend && $(PNPM) build

# ---------------------------------------------------------------------------
# Tests / quality
# ---------------------------------------------------------------------------
.PHONY: test
test: test-python test-frontend ## Run all tests

.PHONY: test-python
test-python: ## Run pytest with coverage
	$(UV) run pytest --cov=axiom_w --cov-report=term-missing --cov-report=xml

.PHONY: test-frontend
test-frontend: ## Run vitest
	cd frontend && $(PNPM) test

.PHONY: test-mobile
test-mobile: ## Run Compose unit tests
	cd mobile && $(GRADLE) test

.PHONY: lint
lint: ## Lint Python (ruff) and frontend (eslint)
	$(UV) run ruff check .
	$(UV) run ruff format --check .
	cd frontend && $(PNPM) lint

.PHONY: format
format: ## Auto-format Python and frontend
	$(UV) run ruff check --fix .
	$(UV) run ruff format .
	cd frontend && $(PNPM) format

.PHONY: typecheck
typecheck: ## Static type-check
	$(UV) run mypy axiom_w backend
	cd frontend && $(PNPM) typecheck

.PHONY: ci
ci: lint typecheck test ## Full CI gate (run before pushing)

# ---------------------------------------------------------------------------
# Figures / results
# ---------------------------------------------------------------------------
.PHONY: figures
figures: ## Regenerate all results/ figures
	$(UV) run python -m axiom_w.cli.run_demo --emit-figures --out results/figures

# ---------------------------------------------------------------------------
# Patent hygiene (W6)
# ---------------------------------------------------------------------------
.PHONY: notices
notices: ## Verify THIRD-PARTY-NOTICES.md matches lockfiles
	@echo "TODO (W6): cross-check pyproject.toml + pnpm-lock.yaml against THIRD-PARTY-NOTICES.md"

.PHONY: ip-pass
ip-pass: ## Run the W6 patent hygiene grep (no Math.random in non-replay code)
	@echo "Checking for forbidden randomness sources outside cli/make_replay.py..."
	@! grep -rn "np\.random\|Math\.random" axiom_w backend frontend/src \
		--exclude-dir=node_modules \
		| grep -v "axiom_w/cli/make_replay.py" \
		| grep -v "// allow-randomness"

# ---------------------------------------------------------------------------
# Supabase
# ---------------------------------------------------------------------------
.PHONY: supabase-keepalive
supabase-keepalive: ## Hit the keepalive Edge Function (defeats Free auto-pause)
	curl -fsS "$${SUPABASE_URL}/functions/v1/keepalive" \
		-H "Authorization: Bearer $${SUPABASE_ANON_KEY}" \
		-H "Content-Type: application/json" \
		-d '{}' | jq

.PHONY: supabase-migrate
supabase-migrate: ## Apply Supabase migrations from infra/supabase/migrations
	supabase db push --db-url "$${SUPABASE_DB_URL}"

# ---------------------------------------------------------------------------
# Cleanup
# ---------------------------------------------------------------------------
.PHONY: clean
clean: ## Remove build artefacts
	rm -rf build dist *.egg-info .pytest_cache .ruff_cache .mypy_cache .coverage coverage.xml htmlcov
	rm -rf frontend/dist frontend/.vite
	cd mobile && $(GRADLE) clean || true

.PHONY: clean-deep
clean-deep: clean ## Clean + remove venvs and node_modules
	rm -rf .venv frontend/node_modules

# ---------------------------------------------------------------------------
# Release (W8)
# ---------------------------------------------------------------------------
.PHONY: release-tag
release-tag: ## Tag the freeze commit as v0.3.0-pitch (W8 only)
	@if [ "$$(git rev-parse --abbrev-ref HEAD)" != "pitch/freeze" ]; then \
		echo "Refusing to tag — must be on pitch/freeze branch"; exit 1; \
	fi
	git tag -s v0.3.0-pitch -m "v0.3.0-pitch — OEM-pitch deliverable freeze"
	@echo "Push manually with: git push origin v0.3.0-pitch"
