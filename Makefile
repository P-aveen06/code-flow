SHELL := /bin/bash
.DEFAULT_GOAL := help

.PHONY: charts help install test lint dev analyze-flagsmith flagsmith-setup flagsmith-setup-dry-run flagsmith-setup-sim flagsmith-setup-app-flow flagsmith-setup-app-flow-dry-run simulate-dry-run simulate simulate-signin-dry-run simulate-signin simulate-app-flow-dry-run simulate-app-flow panel-profiles skill-zip

help:
	@echo "charts   Build light and dark experiment charts"
	@echo "install  Install Python and web dependencies"
	@echo "test     Run Python tests (including scripts), web build, and web tests"
	@echo "lint     Check Python lint (including scripts) and project formatting"
	@echo "skill-zip Package the standalone MVP Fit Check skill"
	@echo "dev      Run the API and web dev servers (Ctrl-C stops both)"
	@echo "analyze-flagsmith       Analyze recent commits in the Flagsmith API"
	@echo "flagsmith-setup          Set up Flagsmith Production for the web app"
	@echo "flagsmith-setup-dry-run  Preview Production setup using read-only API requests"
	@echo "flagsmith-setup-sim      Set up Flagsmith Development for simulations"
	@echo "flagsmith-setup-app-flow  Create the app_flow and ui_* flags in Development"
	@echo "flagsmith-setup-app-flow-dry-run  Preview those flags using read-only API requests"
	@echo "simulate-dry-run         Rehearse flow_view offline with the default reviewer panel"
	@echo "simulate                 Run flow_view in the simulation environment with the default panel"
	@echo "simulate-signin-dry-run  Rehearse the github_signin import funnel offline"
	@echo "simulate-signin          Run the github_signin import funnel in the simulation environment"
	@echo "simulate-app-flow-dry-run  Rehearse the app_flow journeys offline with the default panel"
	@echo "simulate-app-flow           Run the app_flow journeys in the simulation environment"
	@echo "panel-profiles          Show the default reviewer panel's traits offline"

analyze-flagsmith:
	bash examples/analyze_flagsmith.sh

flagsmith-setup:
	python3 scripts/flagsmith_setup.py

flagsmith-setup-dry-run:
	python3 scripts/flagsmith_setup.py --dry-run

flagsmith-setup-sim:
	python3 scripts/flagsmith_setup.py --environment Development

flagsmith-setup-app-flow:
	python3 scripts/flagsmith_setup.py --environment Development --only app-flow

flagsmith-setup-app-flow-dry-run:
	python3 scripts/flagsmith_setup.py --environment Development --only app-flow --dry-run

simulate-dry-run:
	cd simulator && uv run python simulate.py --experiment flow_view --panel default --dry-run

simulate:
	cd simulator && uv run python simulate.py --experiment flow_view --panel default

simulate-signin-dry-run:
	cd simulator && uv run python simulate.py --experiment github_signin --panel default --dry-run

simulate-signin:
	cd simulator && uv run python simulate.py --experiment github_signin --panel default

simulate-app-flow-dry-run:
	cd simulator && uv run python simulate.py --experiment app_flow --panel default --limit 500 --dry-run

simulate-app-flow:
	cd simulator && uv run python simulate.py --experiment app_flow --panel default --limit 500

panel-profiles:
	cd simulator && uv run python simulate.py --panel default --profiles

install:
	cd analyzer && uv sync
	cd server && uv sync
	cd simulator && uv sync
	cd web && npm install

skill-zip:
	mkdir -p dist
	@archive_dir=$$(mktemp -d "$(CURDIR)/dist/.skill-zip.XXXXXX") && \
	  trap 'rm -f "$$archive_dir/mvp-fit-check.zip"; rmdir "$$archive_dir" 2>/dev/null || true' EXIT && \
	  cd skills && zip -qr "$$archive_dir/mvp-fit-check.zip" mvp-fit-check/SKILL.md mvp-fit-check/README.md mvp-fit-check/LICENSE \
	    mvp-fit-check/references mvp-fit-check/templates mvp-fit-check/scripts \
	    mvp-fit-check/examples mvp-fit-check/docker mvp-fit-check/tests \
	    -x '*/.env' '*/.env.*' '*/.runs/*' '*/.venv*/*' '*/__pycache__/*' \
	       '*/.pytest_cache/*' '*/.ruff_cache/*' '*/.DS_Store' && \
	  zip -q "$$archive_dir/mvp-fit-check.zip" mvp-fit-check/docker/.env.example \
	    mvp-fit-check/templates/.env.example && \
	  mv "$$archive_dir/mvp-fit-check.zip" "$(CURDIR)/dist/mvp-fit-check.zip"
	mkdir -p web/public/downloads && cp dist/mvp-fit-check.zip web/public/downloads/mvp-fit-check.zip

test:
	cd analyzer && uv run pytest
	cd server && uv run pytest
	cd server && uv run pytest ../scripts/tests
	cd simulator && uv run pytest
	cd simulator && uv run pytest ../skills/mvp-fit-check/tests
	cd web && npm run build
	cd web && npm test

lint:
	cd analyzer && uv run ruff check . && uv run ruff format --check .
	cd server && uv run ruff check . ../scripts && uv run ruff format --check .
	cd simulator && uv run ruff check . && uv run ruff format --check .
	uv run --project simulator ruff check --target-version py310 skills/mvp-fit-check && uv run --project simulator ruff format --check --target-version py310 skills/mvp-fit-check

dev:
	@set -m; \
	trap 'kill -TERM -- -$$server_pid -$$web_pid 2>/dev/null; wait' EXIT; \
	trap 'exit 130' INT; \
	trap 'exit 143' TERM; \
	(cd server && exec uv run uvicorn app.main:app --reload --port 8787) & server_pid=$$!; \
	(cd web && exec npm run dev) & web_pid=$$!; \
	wait

charts:
	uv run --with 'matplotlib>=3.8,<4' python scripts/charts/build_charts.py
