.PHONY: check-prereqs setup-lima destroy-lima setup-e2b e2b-down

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
