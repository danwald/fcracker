# Proposal

## Why

E2B Embed runs Firecracker, which needs Linux with `/dev/kvm`. On this Mac that means a Lima VM using
Apple's Virtualization.framework with nested virtualization (M3+, macOS 15+). The host now passes
`make check-prereqs`, but there is no VM yet, so the guest checks (and Phase 0 tasks 2.2/2.3 of
`phase-0-prereqs`) cannot run. Creating the VM by hand is error-prone and hard to reproduce.

## What Changes

- Add `lima/fcracker.yaml`, a versioned Lima config: Ubuntu LTS (arm64, 4 KiB pages), `vmType: vz`,
  `nestedVirtualization: true`, rootful Docker + Compose, `/dev/kvm` usable by the VM user.
- Security defaults for a guest that will host untrusted code: **no host directory mounts** and
  `networkOpts.hostLoopback: false` so the guest cannot reach services on the Mac's loopback.
- Add `scripts/setup-lima.sh`: idempotent; creates the VM if missing, starts it if stopped, then runs
  `scripts/check-prereqs.sh`. CPU/memory/disk overridable via `LIMA_CPUS`, `LIMA_MEMORY`, `LIMA_DISK`.
- Add `make setup-lima` and `make destroy-lima` (the latter deletes the VM; asks for confirmation).

## Capabilities

### New Capabilities

None. Developer tooling with no system behavior to specify (`skip_specs: true`).

### Modified Capabilities

None.

## Impact

- New files: `lima/fcracker.yaml`, `scripts/setup-lima.sh`; `Makefile` and `README.md` updated.
- First run downloads an Ubuntu cloud image and Docker packages (network, ~1-2 GB) and reserves VM
  memory (default 8 GiB of the host's 18 GB).
- Out of scope: installing E2B Embed (next change), host-side tooling installs.
