# Design

## Context

See proposal.md. Templates are built from the Mac with the E2B SDK; files cannot be uploaded with
`copy()` because port 5008 stays inside the VM, so anything the build needs travels inside a build step.
The installed service (wheel) has no uv at run time and must still list environments.

## Goals / Non-Goals

**Goals:** every package in a template is fixed by a committed, hash-checked lock; direct dependencies
may move only within their major version; the service reads environments without running uv.

**Non-Goals:** per-environment Python versions (all templates stay on 3.12), private indexes.

## Decisions

1. **One uv project per environment, not a workspace.** `environments/<name>/pyproject.toml` declares
   `[project] name = "fcracker-env-<name>"`, `requires-python = ">=3.12,<3.13"`, `dependencies`, and
   `[tool.uv] package = false`, so uv locks it without building anything. A workspace would share one
   lock across environments and couple their upgrades.

2. **Major-bound rule via `packaging`.** Parse each dependency with `packaging.requirements.Requirement`;
   reject URLs; take the lower bound from `==`, `~=` or `>=`; require that the specifier set excludes
   `<major+1>.0`. This accepts `~=X.Y`, `~=X.Y.Z`, `==X.Y.Z` and `>=X.Y,<X+1` with one rule.
   `requires-python` must allow the template's Python (3.12). Adds `packaging` as a direct dependency.

3. **Service reads `uv.lock` with `tomllib`.** The root package (`source = {virtual = "."}`) names the
   direct dependencies; their `version` fields are the locked versions. No uv at run time.

4. **Install from an exported, hashed requirements list.** `uv export --frozen --no-emit-project
   --format requirements-txt` produces the complete locked set with `--hash` lines. The build step bakes
   it in base64 (as with the runner), installs uv pinned to the host's version, runs
   `uv pip install --system --require-hashes --no-deps`, then removes uv so the sandbox has no extra
   installer. `--frozen` means a stale lock is not silently re-resolved; staleness is caught first by
   `uv lock --check`.

5. **Lock freshness gates.** `make lock-envs [ENV=]` runs `uv lock` (optionally `--upgrade`, which still
   honours the ranges). `make test` and `build_envs.py` run `uv lock --check` per environment.

## Risks / Trade-offs

- [uv version inside the image differs from the host's] -> pin it to the host's `uv --version` at build
  time; recorded in the template build log.
- [Locks are cross-platform; the guest is linux/aarch64] -> uv's universal lock includes markers and
  hashes for all wheels; `uv pip install` selects the matching one.
- [Editing `pyproject.toml` without relocking] -> fails `make test` and the build, by design.
