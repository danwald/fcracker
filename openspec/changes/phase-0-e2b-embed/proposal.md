# Proposal

## Why

Phase 0 has to answer one question before any application code is written: can Firecracker, via self-hosted
E2B Embed, run on this M3 Mac inside the `fcracker` Lima VM? The VM now meets E2B Embed's documented
requirements (arm64 kernel 7.0 >= 6.10, `/dev/kvm`, `/dev/net/tun`, 4 KiB pages, Docker 29 / Compose 5.8,
cgroup v2) except memory: it has 8 GiB against a recommended 12 GiB. Booting one sandbox end to end proves
or disproves the target runtime cheaply.

## What Changes

- Install E2B Embed (`e2b-dev/runtime`, `embed/compose`) inside the VM, **pinned to commit
  `08b89af151af03fd58f215de5f776412a35684e8`** (stack images v0.32.0, Firecracker v1.17), not `main`.
- Size the sandbox memory pool for **one `base` sandbox**: `HUGEPAGES=256` (512 MiB), keeping the VM at
  8 GiB. A second concurrent create is refused with a 503 by design.
- Forward only the client ports (3000 API, 3001 dashboard, 3002 sandbox proxy) from the VM to the Mac's
  loopback; keep the other nine, including the unauthenticated orchestrator API on 5008, inside the VM.
- Add `scripts/setup-e2b.sh` (idempotent: fetch the pinned files, apply overrides, `docker compose up -d
  --wait`, export SDK settings) and `make setup-e2b` / `make e2b-down` / `make e2b-smoke`.
- Add a Python smoke test run from the Mac with the E2B SDK: create a `base` sandbox, run a command, kill it.
- Extend `check-prereqs.sh` with the two E2B-specific guest checks it lacks: kernel >= 6.10 and `/dev/net/tun`.

## Capabilities

### New Capabilities

None. Infrastructure for the spike, with no system behavior to specify yet (`skip_specs: true`). The
execution API's behavior gets specs in Phase 1.

### Modified Capabilities

None.

## Impact

- `lima/fcracker.yaml` changes (port-forward rules); the VM must be restarted once to apply them.
- New: `scripts/setup-e2b.sh`, `e2b/` (pin + overrides), smoke test; `Makefile`, `README.md` and
  `scripts/check-prereqs.sh` updated.
- First `up` pulls about 21 containers' images plus ~60 MB of Firecracker artifacts inside the VM.
- Writes `.e2b/sdk.env` on the Mac containing a local API key; it must be git-ignored.
- Out of scope: the execution API, sandbox egress policy, pause/resume and snapshots, custom templates.
