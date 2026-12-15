.PHONY: check-prereqs setup-lima destroy-lima

LIMA_VM ?= fcracker

check-prereqs: ## Read-only check of Phase 0 host/Lima prerequisites
	@scripts/check-prereqs.sh

setup-lima: ## Create/start the Lima VM from lima/fcracker.yaml, then check prerequisites
	@LIMA_VM=$(LIMA_VM) scripts/setup-lima.sh

destroy-lima: ## Stop and delete the Lima VM (asks first)
	@read -r -p "Delete Lima VM '$(LIMA_VM)' and its disk? [y/N] " ans && [ "$$ans" = "y" ] && limactl delete --force $(LIMA_VM)
