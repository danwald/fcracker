# Tasks

## 1. Project scaffold

- [x] 1.1 Add `pyproject.toml` (Python 3.12+, fastapi, uvicorn, pydantic, e2b==2.46.0; dev: pytest, pytest-asyncio, httpx, ruff, mypy) and the empty `fcracker/` package; verify `uv sync` succeeds and `uv run ruff check .` and `uv run mypy` pass

## 2. Runner

- [x] 2.1 Add `runner/runner.py` (stdlib-only: load code, call entrypoint with kwargs, write result.json with ok/error incl. EntrypointNotFound and ResultNotSerializable); verify `tests/unit/test_runner.py` covers hello world, kwargs, print capture, exception, missing entrypoint, unserializable result

## 3. Models, environments and backend interface

- [x] 3.1 Add `fcracker/models.py` (RunRequest with timeout_s 1-300 default 30, RunResult, RunError); verify unit tests for validation bounds and defaults
- [x] 3.2 Add `fcracker/environments.py` (discover `environments/*/requirements.txt`, enforce `==` pins) and environments `minimal` and `data` (numpy, pandas pinned); verify unit tests for discovery and the unpinned-requirement rejection
- [ ] 3.3 Add `fcracker/backends/base.py` (SandboxBackend Protocol, BackendUnavailable) and test double `tests/local_backend.py`; verify mypy strict passes

## 4. API

- [ ] 4.1 Add `fcracker/api.py` with `POST /run` and `GET /environments`, error mapping (404, 422, 503); verify `tests/unit/test_api.py` covers every code-execution and execution-environments scenario that does not need real isolation
- [ ] 4.2 Add `make test` and `make serve`; verify both run as documented

## 5. E2B backend and environment builds

- [ ] 5.1 Add `scripts/build_envs.py` building `fcracker-<name>` templates (runner baked via run_cmd, cpu 1, 512 MiB) and `make build-envs [ENV=name]`; verify both environments build and a rebuild without changes is fast
- [ ] 5.2 Add `fcracker/backends/e2b.py` (AsyncSandbox, no internet, command timeout + sandbox timeout, kill in finally, 503 mapping); verify mypy strict and a manual `/run` hello world through `make serve`

## 6. End-to-end tests

- [ ] 6.1 Add `tests/e2e` happy paths: hello world, kwargs round-trip, print capture, `numpy`/`pandas` versions equal the pins in `data`, stdlib-only code in `minimal`; verify `make test-e2e` passes
- [ ] 6.2 Add `tests/e2e` guardrails: undeclared library -> ModuleNotFoundError, exception, infinite loop -> timeout within bound, no network, no state between calls; verify `make test-e2e` passes
- [ ] 6.3 Document environments, `build-envs`, `serve`, `test`, `test-e2e` and the `/run` contract with a curl example in `README.md`; verify the curl example works against `make serve`
