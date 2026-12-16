# Design

## Context

See proposal.md for motivation and specs/ for the required behavior. Runtime path:

```
client --HTTP--> FastAPI (Mac) --E2B SDK, 127.0.0.1:3000/3002--> E2B Embed (Lima VM)
                     |                                               |
                     | SandboxBackend.run(env, request, timeout)     v
                     +-------------------------------------> Firecracker microVM
                                                             template fcracker-<env>
                                                             /opt/fcracker/runner.py
                                                             + pinned libraries
```

Constraints from Phase 0: one sandbox at a time (512 MiB pool), port 5008 not reachable from the Mac.

## Goals / Non-Goals

**Goals:** a thin service whose only security-relevant job is choosing the template, passing bytes and
enforcing the time limit; all isolation comes from Firecracker. Swapping the backend touches one module.

**Non-Goals:** async jobs, caller auth, warm pools, per-call memory/CPU settings (fixed by the template).

## Decisions

1. **Layout.** One package `fcracker/` (no `src/`): `models.py` (Pydantic request/result),
   `environments.py` (read `environments/`), `backends/base.py` (Protocol), `backends/e2b.py`,
   `api.py` (FastAPI). `runner/runner.py` is standalone, stdlib-only, and never imported by the service.

2. **Runner contract via files, not stdout.** The backend writes `/tmp/job/request.json`
   (`{code, entrypoint, kwargs}`), runs `python /opt/fcracker/runner.py /tmp/job`, then reads
   `/tmp/job/result.json` (`{status, result | error}`). The code's own prints stay in the command's
   stdout/stderr, so user output can never forge a result. A missing or unparsable result file means the
   process died (e.g. OOM) and is reported as `error` with type `RunnerCrashed`.
   Alternative: a sentinel line on stdout. Rejected: user code can print the sentinel.

3. **Runner is baked into the template without `copy()`.** `copy()` uploads through port 5008, which stays
   closed. The build adds the runner with `run_cmd` writing a base64 string of `runner.py`. The template
   is then self-contained and the service only ships the job.

4. **Environment = E2B template `fcracker-<name>`.** `Template().from_python_image("3.12")
   .pip_install([...pins]) .run_cmd(<install runner>)`, built with `cpu_count=1, memory_mb=512` to fit
   the one-sandbox pool. Pins are validated (`name==version`) before any build. E2B's layer cache makes
   rebuilding an unchanged environment a near no-op, which satisfies "leaves unchanged environments".
   Starting set: `minimal` (stdlib only) and `data` (numpy, pandas). Adding one is a new directory.

5. **Async SDK.** `AsyncSandbox.create(template, timeout=timeout_s + 30, allow_internet_access=False)`;
   the run uses `commands.run(..., timeout=timeout_s)`. The sandbox is killed in `finally`. A command
   timeout maps to `status: timeout`; the sandbox-level timeout is a second, host-side kill if the
   service dies mid-call.

6. **Error mapping.** Unknown environment -> 404 before any sandbox. Sandbox create refused (E2B 503/429,
   connection error) -> 503 `unavailable`. Everything that happens to the user's code -> 200 with
   `status` `ok | error | timeout`.

7. **Tests.** `tests/unit` runs without the VM: the runner is exercised directly with a local Python, and
   the API uses a `LocalProcessBackend` test double that runs the runner in a subprocess (test-only,
   provides no isolation). `tests/e2e` (pytest marker `e2e`, `make test-e2e`) drives the real API in
   process with the E2B backend and needs the stack up plus built environments. Both suites assert the
   same spec scenarios, so the double cannot drift from the contract.

## Risks / Trade-offs

- [Template builds may not fit the 512 MiB pool alongside a running sandbox] -> build sequentially with
  nothing else running; if builds fail on memory, raise `HUGEPAGES` to 512 (1 GiB).
- [Sandbox create latency adds to every call] -> acceptable for v1; warm pools are a later change.
- [`allow_internet_access=False` semantics on Embed unverified] -> covered by an e2e test; failing it
  blocks the change.
- [pandas import time and memory in 512 MiB] -> measured in e2e; trim the `data` environment if needed.
