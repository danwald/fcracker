# fcracker

An HTTP service that runs untrusted Python function calls in Firecracker microVMs. A caller sends code,
an entrypoint name and keyword arguments; fcracker boots a fresh microVM from a prebuilt template, calls
the function, returns its JSON result, and kills the microVM. Each call is time-boxed, has no internet
access, and can only import the libraries pinned for the environment it names.

The microVMs come from a self-hosted [E2B Embed](https://github.com/e2b-dev/runtime) stack running inside
a Lima VM on an Apple Silicon Mac. The FastAPI service runs on the Mac.

```text
client --HTTP--> fcracker (FastAPI, Mac, 127.0.0.1:8000)
                    |
                    | E2B SDK over 127.0.0.1:3000 (API) and :3002 (sandbox proxy)
                    v
Lima VM "fcracker"  (vz, nested virtualization, 6 vCPU / 8 GiB / 60 GiB, no host mounts)
  E2B Embed (docker compose) --> orchestrator --> Firecracker microVM, one per call
                                                  template fcracker-<environment>
                                                  /opt/fcracker/runner.py + pinned libraries
```

## Requirements

`make check-prereqs` checks all of these and exits non-zero if any fails.

| Requirement | Why / threshold |
| --- | --- |
| Apple Silicon M3 or later | nested virtualization (`/dev/kvm` in the Lima VM) |
| macOS 15 or later | nested virtualization |
| RAM | fails below 16 GB, warns below 32 GB |
| Free disk | fails below 20 GB, warns below 40 GB |
| [Homebrew](https://brew.sh) and Lima 2.0+ | `brew install lima`; `lima/fcracker.yaml` sets `minimumLimaVersion: 2.0.0` |
| [uv](https://docs.astral.sh/uv/) | runs Python, tests and builds |
| Docker on Mac | optional; `check-prereqs` only warns without it. No target uses host Docker |
| Internet access | first setup pulls Ubuntu, Docker, E2B Embed images and PyPI packages |

The Lima VM installs its own Docker; E2B Embed runs there, not on the Mac.

## Quick start

From a fresh clone, run these in order:

```bash
make check-prereqs   # read-only host checks (guest checks are skipped until the VM exists)
make setup-lima      # create and start the Lima VM, then re-run the checks including the guest
make setup-e2b       # install E2B Embed at embed/PIN in the VM, start it, write .e2b/sdk.env
make e2b-smoke       # boot one "base" sandbox from the Mac and run a command in it
make build-envs      # build environments/* into E2B templates fcracker-<name>
make test            # ruff, mypy and unit tests; needs no VM
make test-e2e        # end-to-end tests through the real API, E2B Embed and Firecracker
```

| Step | Measured duration |
| --- | --- |
| first `make setup-e2b` | 9m24s (pulls images and builds the `base` template) |
| sandbox create (`make e2b-smoke` prints it) | about 350-470 ms |

All `make setup-*` targets are safe to re-run. After a Mac reboot, `make setup-lima` starts the stopped VM
and `make setup-e2b` brings the stack back up. `LIMA_VM=<name>` selects a VM other than `fcracker`.

## API

Start the service on the Mac (loads `.e2b/sdk.env`):

```bash
make serve           # uvicorn fcracker.main:app on http://127.0.0.1:8000; OpenAPI UI at /docs
```

`GET /environments` lists the environments and their pinned packages. `POST /run` runs one call:

```bash
curl -s http://127.0.0.1:8000/run -H 'content-type: application/json' -d '{
  "environment": "minimal",
  "code": "def main(name):\n    print(\"called\")\n    return {\"greeting\": \"hello \" + name}\n",
  "kwargs": {"name": "world"},
  "timeout_s": 30
}'
```

Request fields:

| Field | Required | Meaning |
| --- | --- | --- |
| `environment` | yes | name of a directory under `environments/` |
| `code` | yes | Python source defining the entrypoint |
| `entrypoint` | no, `main` | function to call; must be a Python identifier |
| `kwargs` | no, `{}` | JSON object passed as keyword arguments |
| `timeout_s` | no, `30` | 1-300 seconds |

Response fields: `status`, `result` (the return value; must be JSON-serializable), `error`
(`{type, message, traceback}` or `null`), `stdout`, `stderr`, `duration_ms`. Printed output never mixes
with `result`: the runner writes the result to a file, not stdout.

| HTTP | `status` | When |
| --- | --- | --- |
| 200 | `ok` | the function returned |
| 200 | `error` | the code raised, the entrypoint is missing (`EntrypointNotFound`), the result is not JSON (`ResultNotSerializable`), or the process died (`RunnerCrashed`) |
| 200 | `timeout` | the call ran past `timeout_s` |
| 404 | - | unknown environment; no sandbox is started |
| 422 | - | the request body is invalid |
| 503 | `unavailable` | E2B could not start a sandbox; the code did not run |

The API has no caller authentication. Keep it on 127.0.0.1.

## Environments

An environment is a uv project in `environments/<name>/`: a `pyproject.toml` declaring its libraries and
a committed `uv.lock` that pins every package, transitive ones included, with hashes. The template
`fcracker-<name>` gets exactly the locked set, installed hash-checked with uv at build time (uv is then
removed). Nothing is installed per call.

| Environment | Declared | Locked |
| --- | --- | --- |
| `minimal` | nothing (standard library only) | - |
| `data` | `numpy~=2.5`, `pandas~=3.1`, `scikit-learn~=1.10` | see `environments/data/uv.lock` |

Direct dependencies may only take minor and patch updates: each needs a lower bound and must exclude the
next major version. Accepted: `~=X.Y`, `~=X.Y.Z`, `==X.Y.Z`, `>=X.Y,<X+1`. Rejected: `>=X.Y` (no upper
bound), `>=X.Y,<X+2`, `<X` (no lower bound), URLs. `requires-python` must allow 3.12.

To add or change one:

1. Create or edit `environments/<name>/pyproject.toml` (copy `environments/data/pyproject.toml`; keep
   `[tool.uv] package = false`). The name must match `^[a-z0-9][a-z0-9-]*$`.
2. Lock it: `make lock-envs ENV=<name>`. Commit `uv.lock`. `make test` fails while a lock is stale.
3. Build its template: `make build-envs ENV=<name>`. The build refuses a stale lock.
4. Restart `make serve`. The service reads `environments/` once at startup.

To pick up newer minor or patch releases within the declared ranges: `make lock-envs UPGRADE=1`
(optionally with `ENV=<name>`), review the `uv.lock` diff, then `make build-envs`.

Templates are built with 1 vCPU and 512 MiB to fit the one-sandbox pool (see [Limits](#limits)). Build
with nothing else running in E2B. Inside a sandbox `/tmp` is a ~240 MB in-memory tmpfs; the root disk
has about 10 GB.

## Security notes

- Each call runs in its own Firecracker microVM, created with `allow_internet_access=False` and killed
  afterwards. The `test_no_network` e2e test guards the no-internet rule.
- Only guest ports 3000-3002 (E2B API, dashboard, sandbox proxy) are forwarded, to the Mac's 127.0.0.1.
  Port 5008, E2B's unauthenticated orchestrator API, stays inside the VM. That is why the runner is baked
  into templates by a build step instead of uploaded with `copy()`, which needs 5008.
- The Lima VM has no host mounts and `hostLoopback: false`, so it cannot read the Mac's files or reach
  its loopback services.
- `.e2b/sdk.env` holds the local E2B API key. It is git-ignored and written with mode 600.
- E2B Embed is an evaluation package, not a production deployment.

## Limits

- One sandbox at a time. `HUGEPAGES=384` in `embed/overrides.env` gives 768 MiB of 2 MiB hugepages: room
  for one 512 MiB sandbox plus what the orchestrator holds. Calls, template builds and e2e tests share
  that slot. Each further concurrent sandbox needs 256 more pages and a re-run of `make setup-e2b`.
- Memory and CPU per call are fixed by the template (512 MiB, 1 vCPU); only the time limit is per call.
- Every call pays the sandbox create latency; there is no warm pool.

## Troubleshooting

| Symptom | Fix |
| --- | --- |
| `/run` returns 503 `unavailable`, E2B reports not enough capacity | the hugepage pool is in use: wait for the other sandbox (another call, build or test run) to finish; sandboxes left by a dead service expire `timeout_s` + 30 s after creation |
| still out of capacity, or the stack misbehaves | `make e2b-down`, then `make setup-e2b` |
| `.e2b/sdk.env missing` | run `make setup-e2b` |
| `Lima VM 'fcracker' is not running` | run `make setup-lima` |
| the VM itself is broken | `make destroy-lima` (asks first, deletes the VM disk), then start again from `make setup-lima` |
| a guest check fails in `make check-prereqs` | follow its `->` hint; `nestedVirtualization` and `/dev/kvm` need an M3+ Mac on macOS 15+ |

## Development

| Path | Contents |
| --- | --- |
| `fcracker/` | the service: `models`, `environments`, `service`, `api`, `backends/` (protocol + E2B), `main` (ASGI app) |
| `fcracker/runner.py` | stdlib-only script baked into every template at `/opt/fcracker/runner.py`; never imported by the service |
| `environments/` | environment uv projects (`pyproject.toml` + `uv.lock`) |
| `scripts/` | prerequisite check, Lima and E2B setup, `build_envs.py` |
| `lima/`, `embed/` | Lima VM definition; E2B Embed pin, `.env` overrides and smoke test |
| `tests/unit/`, `tests/e2e/` | unit tests (no VM; the runner runs in a local subprocess) and e2e tests (marker `e2e`) |
| `openspec/` | change proposals, designs and specs |

`make test` runs the quality gates: `ruff check`, `ruff format --check`, `mypy` (strict) and `pytest`
without the `e2e` marker.

## Building the package

```bash
make build           # uv build into dist/, then twine check --strict; never uploads
```

This writes `dist/fcracker-<version>.tar.gz` and `dist/fcracker-<version>-py3-none-any.whl`. The wheel
contains the `fcracker` package, the runner and a copy of `environments/` (as `fcracker/_environments`),
so an installed service knows the same environments (`pyproject.toml` + `uv.lock`) the templates were built
from: rebuild the package
after re-locking. The sdist adds `tests/`; Lima, E2B Embed, scripts and openspec stay in the repo.
`dist/` is git-ignored. Run the installed service with `uvicorn fcracker.main:app` and the E2B
settings from `.e2b/sdk.env` in its environment.

## License

MIT; see [LICENSE](LICENSE).
