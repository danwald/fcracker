# Proposal

## Why

Environments are declared today as `requirements.txt` files of exact pins. That pins only the top-level
libraries: their dependencies (for example pandas' `python-dateutil`) resolve fresh at every build, so two
builds of the same environment can differ. The project already uses uv; declaring each environment as a
uv project with a committed `uv.lock` pins every package, transitive ones included, with hashes, and lets
direct dependencies take minor and patch updates deliberately while never crossing a major version.

## What Changes

- **BREAKING (for environment authors)**: `environments/<name>/requirements.txt` is replaced by
  `environments/<name>/pyproject.toml` plus a committed `environments/<name>/uv.lock`.
- Direct dependencies may use only ranges that stay within one major version: `~=X.Y`, `~=X.Y.Z`,
  `==X.Y.Z`, or `>=X.Y,<X+1`. Unbounded, major-crossing, lower-bound-free and URL requirements are
  rejected.
- Templates install exactly the locked set, hash-checked, via uv; nothing outside the lock is installed.
- New `make lock-envs [ENV=name]`; `make test` fails when any environment's lock is out of date.
- `GET /environments` reports the locked version of each direct dependency.
- The wheel bundles each environment's `pyproject.toml` and `uv.lock`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `execution-environments`: environments are uv projects with lockfiles; minor-range rule for direct
  dependencies; installs come from the lock; versions reported and asserted come from the lock.

## Impact

- `fcracker/environments.py`, `scripts/build_envs.py`, `environments/*`, `Makefile`, `pyproject.toml`
  (adds `packaging`), unit tests, e2e test for pinned versions, README.
- Both templates must be rebuilt (`make build-envs`).
