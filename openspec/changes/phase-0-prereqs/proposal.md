# Proposal

## Why

The target runtime is Firecracker microVMs via self-hosted E2B Embed, running inside a Lima Linux VM on an
Apple Silicon Mac (nested virtualization). Several hard requirements must hold before the Phase 0 spike can
succeed: M3+ chip, macOS 15+, a guest with a usable `/dev/kvm`, a 4 KiB page-size kernel, and enough memory
for the E2B stack. Today these are checked by hand, and the host has only 18 GB RAM, so a failure should be
caught early and reported clearly rather than surfacing as an obscure E2B or Firecracker error.

## Changes

- Add `scripts/check-prereqs.sh`, a **read-only** checker that reports `PASS` / `WARN` / `FAIL` per check,
  prints a fix hint for each problem, and exits non-zero if any check fails.
- Host checks: Apple Silicon M3 or later, macOS >= 15, RAM, free disk, Docker CLI + daemon, `uv`, `limactl`.
- Guest checks (only when the Lima VM exists and is running): `vmType=vz` with nested virtualization,
  `/dev/kvm` present and read/writable, `getconf PAGESIZE` = 4096, `aarch64`, VM memory/CPU allocation,
  Docker + Compose available inside the VM.
- Add a `make check-prereqs` target that runs the script.
- The script never installs software, creates or starts VMs, or modifies configuration.

## Capabilities

### New Capabilities

None. This is developer tooling with no system behavior to specify (`skip_specs: true`).

### Modified Capabilities

None.

## Impact

- New files: `scripts/check-prereqs.sh`, `Makefile`.
- Depends on macOS tools (`sysctl`, `sw_vers`, `df`) and, for guest checks, `limactl`.
- Thresholds for RAM, disk and VM sizing are provisional until the spike measures E2B Embed's real usage.
- Out of scope: installing Lima, creating the VM, installing E2B Embed (a later `setup` script/change).
