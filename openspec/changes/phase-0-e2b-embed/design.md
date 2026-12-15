# Design

## Context

See proposal.md for motivation. The stack is:

```
macOS (M3 Pro, 18 GB)
  |  127.0.0.1:3000/3001/3002 only
  v
Lima VM "fcracker"  (vz, nested virt, 6 vCPU / 8 GiB, no host mounts, hostLoopback off)
  |  docker compose (~21 containers, several with network_mode: host)
  v
E2B Embed v0.32.0  --> orchestrator --> Firecracker v1.17 microVM ("base", 512 MiB)
```

Source of truth for E2B behavior is `embed/compose/README.md` in `e2b-dev/runtime` at the pinned commit.

## Goals / Non-Goals

**Goals:**
- `docker compose up -d --wait` reaches `ready` in the VM and the smoke test passes from the Mac.
- A re-run of `make setup-e2b` is a no-op that still passes.
- Record measured facts the earlier research only claimed (boot time, create latency, stack RAM use,
  default egress) in a findings file.

**Non-Goals:**
- Sandbox network egress control, custom templates, pause/resume/snapshot, more than one sandbox at a time.
- Production hardening of E2B Embed itself (README: evaluation package, not a deployment pattern).

## Decisions

1. **Pin a commit, not `main`.** Fetch `compose.yaml` and `.env` from
   `raw.githubusercontent.com/e2b-dev/runtime/<sha>/embed/compose/`. The `.env` at a commit pins every
   image and the Firecracker/kernel/envd versions, so the commit is the single version knob. Store the SHA
   in `e2b/PIN`. Alternative: vendor both files into the repo. Rejected: duplicates upstream and hides
   upgrades; the pinned URL is just as reproducible.

2. **Overrides live in our repo, appended to the fetched `.env`.** `e2b/overrides.env` holds
   `HUGEPAGES=256`. The setup script rewrites the downloaded `.env` and appends the overrides each run,
   so re-fetching never loses them (the README warns upgrades revert optional lines).

3. **Files are pushed into the VM, not mounted.** The VM has no host mounts by design. The script runs
   `curl` inside the VM via `limactl shell` and copies `overrides.env` with `limactl copy`. Install dir:
   `~/e2b` in the guest.

4. **One sandbox: `HUGEPAGES=256`.** 256 x 2 MiB = 512 MiB, exactly one `base` sandbox. VM stays 8 GiB,
   leaving ~7.5 GiB for the stack. Snapshots need the sandbox's memory twice, so pause/snapshot will be
   refused; acceptable for the spike. Raising it later is one line plus `make setup-e2b`.

5. **Forward only 3000-3002 to the Mac.** Lima auto-forwards guest ports to the Mac's 127.0.0.1. Add
   `portForwards` rules to `lima/fcracker.yaml`: allow 3000-3002, then `ignore: true` for everything else.
   Port 5008 (unauthenticated orchestrator control API, also used by `copy()` template builds) stays
   VM-only; open it later only if Phase 2 builds templates with `copy()`.

6. **Smoke test runs on the Mac, not in the VM.** The future FastAPI service runs on the Mac and talks to
   E2B over the forwarded ports, so testing from the Mac exercises the real path. Use
   `uv run --with e2b==2.46.0` (the README's pinned SDK); no `python3-venv` needed in the guest. SDK
   settings come from `/run/e2b/sdk.env` in the `ready` container, copied to git-ignored `.e2b/sdk.env`.

## Risks / Trade-offs

- [8 GiB is below the 12 GiB recommendation; `preflight` does not check RAM] -> watch `host-setup` for
  `FIX: give the host more memory`; fall back to a 10-12 GiB VM (one value in `lima/fcracker.yaml`).
- [arm64 is verified upstream on bare metal, not under nested virtualization on Apple silicon] -> this
  spike is the test; record the outcome either way in the findings.
- [Several services use `network_mode: host` and bind all VM interfaces] -> mitigated by decision 5 and
  `hostLoopback: false`; nothing beyond 3000-3002 reaches the Mac.
- [Running sandboxes end when the orchestrator restarts] -> acceptable; every request uses a fresh sandbox.
- [Local API key on disk] -> `.e2b/` in `.gitignore`.

## Open Questions

- Does `base` reach the internet by default (a secondary source says yes)? Recorded in findings now;
  enforced as part of the Phase 2 backend, which does not change this change's tasks.
