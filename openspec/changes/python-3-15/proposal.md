# Proposal

## Why

The service and every sandbox template run Python 3.12. Python 3.15 is the latest stable release
(3.15.3, 2026-10-09, supported until 2031-10-31). Every package locked by the `data` environment
publishes a 3.15 Linux ARM64 wheel or is pure Python, and the service's own dependencies, ruff, mypy and
unit tests pass on 3.15, so nothing blocks the move.

## What Changes

- Sandbox templates build from the `python:3.15` image (`PYTHON_VERSION = "3.15"`).
- Environments declare `requires-python = ">=3.15,<3.16"` and are re-locked.
- **BREAKING (package consumers)**: the `fcracker` package requires Python 3.15+
  (`requires-python`, classifiers, ruff `target-version`, mypy `python_version`, local `.python-version`).
- README and lockfiles updated; both templates rebuilt.

## Capabilities

### New Capabilities

None. A runtime version bump with no behavior change (`skip_specs: true`).

### Modified Capabilities

None.

## Impact

- `fcracker/environments.py`, `environments/*/pyproject.toml` + `uv.lock`, `pyproject.toml`, `uv.lock`,
  unit tests, README.
- uv 0.9.17 on the host cannot download CPython 3.15 final; it uses the installed 3.15.2 (asdf). Templates
  get the image's 3.15 patch release.
