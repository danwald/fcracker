.PHONY: check-prereqs setup-lima destroy-lima setup-e2b e2b-down e2b-smoke build-envs serve test test-e2e build lock-envs

LIMA_VM ?= fcracker

check-prereqs: ## Read-only check of Phase 0 host/Lima prerequisites
	@scripts/check-prereqs.sh

setup-lima: ## Create/start the Lima VM from lima/fcracker.yaml, then check prerequisites
	@LIMA_VM=$(LIMA_VM) scripts/setup-lima.sh

destroy-lima: ## Stop and delete the Lima VM (asks first)
	@read -r -p "Delete Lima VM '$(LIMA_VM)' and its disk? [y/N] " ans && [ "$$ans" = "y" ] && limactl delete --force $(LIMA_VM)

setup-e2b: ## Install/update E2B Embed (pinned) in the Lima VM and bring it up
	@LIMA_VM=$(LIMA_VM) scripts/setup-e2b.sh

e2b-down: ## Stop the E2B Embed stack in the Lima VM (keeps its data)
	@LIMA_VM=$(LIMA_VM) scripts/setup-e2b.sh down

e2b-smoke: ## Boot one Firecracker sandbox from the Mac and run a command in it
	@test -f .e2b/sdk.env || { echo ".e2b/sdk.env missing -> make setup-e2b" >&2; exit 1; }
	@set -a && . ./.e2b/sdk.env && set +a && uv run --no-project --with e2b==2.46.0 python embed/smoke.py

# Loads the local E2B connection settings written by setup-e2b into the recipe's environment.
WITH_E2B = test -f .e2b/sdk.env || { echo ".e2b/sdk.env missing -> make setup-e2b" >&2; exit 1; }; \
	set -a && . ./.e2b/sdk.env && set +a &&

build-envs: ## Build environments/* into E2B templates (ENV=name for one)
	@$(WITH_E2B) uv run python scripts/build_envs.py $(ENV)

serve: ## Run the API on http://127.0.0.1:8000 against E2B Embed
	@$(WITH_E2B) uv run uvicorn fcracker.main:app --host 127.0.0.1 --port 8000

test: ## Lint, typecheck and run unit tests (no VM needed)
	uv run ruff check .
	uv run ruff format --check .
	uv run mypy
	uv run pytest

test-e2e: ## Run end-to-end tests against E2B Embed (needs setup-e2b and build-envs)
	@$(WITH_E2B) uv run pytest -m e2e -v

build: ## Build the sdist and wheel into dist/ and validate them (never uploads)
	rm -rf dist
	uv build
	uvx twine check --strict dist/*

lock-envs: ## Re-lock environments/* with uv (ENV=name for one; UPGRADE=1 for newer minor/patch versions)
	@for d in $(if $(ENV),environments/$(ENV),environments/*); do \
		echo "==> uv lock $$d"; uv lock $(if $(UPGRADE),--upgrade) --project $$d || exit 1; done
