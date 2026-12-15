# Tasks

## 1. Guest prerequisites

- [x] 1.1 Add guest checks for kernel >= 6.10 and `/dev/net/tun` to `scripts/check-prereqs.sh`; verify `shellcheck` passes and `make check-prereqs` shows both as PASS
- [x] 1.2 Add `portForwards` to `lima/fcracker.yaml` (allow 3000-3002, ignore the rest); verify `limactl validate` passes, then restart the VM and verify `make check-prereqs` still reports 0 FAIL

## 2. Pinned install

- [ ] 2.1 Add `e2b/PIN` (commit `08b89af151af03fd58f215de5f776412a35684e8`), `e2b/overrides.env` (`HUGEPAGES=256`) and `.e2b/` to `.gitignore`; verify `git check-ignore .e2b/sdk.env` matches
- [ ] 2.2 Add `scripts/setup-e2b.sh`: fetch the pinned `compose.yaml` and `.env` into guest `~/e2b`, append overrides, run `docker compose up -d --wait`, copy `sdk.env` to `.e2b/sdk.env`; verify `shellcheck` passes
- [ ] 2.3 Add `make setup-e2b` and `make e2b-down` (`docker compose down` in the guest, keeps data); verify `make -n` shows the expected commands
- [ ] 2.4 Run `make setup-e2b`; verify it exits 0, the stack reaches `ready`, and `docker compose logs orchestrator` shows no hugepage or memory errors

## 3. Smoke test

- [ ] 3.1 Add `e2b/smoke.py` (create `base`, run `echo hello from the sandbox`, kill) and `make e2b-smoke` running it via `uv run --with e2b==2.46.0` with `.e2b/sdk.env` loaded; verify it prints the expected line and exits 0
- [ ] 3.2 Verify from the Mac that 3000-3002 answer on 127.0.0.1 and 5008 does not (`nc -z`)
- [ ] 3.3 Re-run `make setup-e2b` then `make e2b-smoke`; verify the setup is a no-op and the smoke test still passes
- [ ] 3.4 Document `setup-e2b`, `e2b-smoke`, `e2b-down` and the one-sandbox limit in `README.md`; verify the documented commands match the Makefile

## 4. Findings

- [ ] 4.1 Write `docs/phase-0-findings.md` with measured first `up` time, sandbox create latency, VM memory use under the stack (`free -m`), whether `base` reaches the internet by default, and a go/no-go for E2B on this Mac; verify every number cites the command that produced it
