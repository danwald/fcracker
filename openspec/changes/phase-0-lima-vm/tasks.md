# Tasks

## 1. VM definition

- [x] 1.1 Add `lima/fcracker.yaml` (ubuntu-lts base, vz, nested virt, no mounts, hostLoopback false, rootful Docker, `/dev/kvm` rw for the user); verify `limactl validate lima/fcracker.yaml` passes

## 2. Setup script and entry points

- [x] 2.1 Add `scripts/setup-lima.sh` (create if missing, start if stopped, no-op if running, then run `check-prereqs.sh`); verify `shellcheck` passes
- [x] 2.2 Add `make setup-lima` and a confirming `make destroy-lima`; verify `make -n` shows the expected commands
- [x] 2.3 Document both targets in `README.md`; verify the documented commands match the Makefile

## 3. Integration check

- [x] 3.1 Run `make setup-lima` and verify `make check-prereqs` reports 0 FAIL including all guest checks; then close tasks 2.2 and 2.3 of `phase-0-prereqs`
- [x] 3.2 Re-run `make setup-lima` on the running VM and verify it is a no-op that still passes
