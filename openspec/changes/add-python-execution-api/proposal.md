# Proposal

## Why

Phase 0 proves a Firecracker microVM can run on this Mac via E2B Embed. The goal is an API that runs
untrusted Python functions safely: callers send code, an entrypoint and keyword arguments, and get the
return value back, with each call isolated in its own microVM, time-boxed, and limited to a fixed,
pre-approved set of Python libraries. It must be provable end to end with automated tests.

## What Changes

- New HTTP service (FastAPI): `POST /run` executes one function call synchronously and returns its result;
  `GET /environments` lists the available execution environments.
- New **execution environments**: each is a named, static set of Python libraries declared in the repo
  (`environments/<name>/requirements.txt`, pinned versions) and baked into an E2B template at build time.
  Nothing is installed at request time.
- New in-sandbox **runner** that loads the caller's code, calls the entrypoint with the JSON kwargs and
  returns a JSON result (value, or error type/message/traceback), keeping the code's own stdout/stderr
  separate.
- A pluggable sandbox backend interface with an E2B (Firecracker) implementation; every request uses a
  fresh sandbox that is always killed afterwards, with no internet access.
- Test suites: unit tests (no VM needed) and end-to-end tests against the real E2B stack covering the
  happy paths (hello world, importing each environment's libraries, kwargs round-trip) and guardrails
  (library not in the environment, exception, timeout, no network).

## Capabilities

### New Capabilities

- `code-execution`: the `/run` contract: request and result shapes, function-call semantics, error
  reporting, time limit, isolation and network policy per call.
- `execution-environments`: declaring environments as static library sets, building them, listing them,
  and selecting one per call.

### Modified Capabilities

None.

## Impact

- New Python project (`pyproject.toml`, `fcracker/` package, `tests/`), `environments/`, build script and
  Makefile targets (`build-envs`, `serve`, `test`, `test-e2e`).
- Depends on the running E2B Embed stack and `.e2b/sdk.env` from `phase-0-e2b-embed` for e2e tests.
- One concurrent sandbox (`HUGEPAGES=256`); environment builds and e2e tests run sequentially.
- Out of scope: async/job API, authentication of API callers, warm pools, resource limits beyond time and
  the sandbox's fixed memory, other backends (microsandbox, agent-sandbox).
