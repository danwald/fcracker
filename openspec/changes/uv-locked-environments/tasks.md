# Tasks

## 1. Environment model

- [x] 1.1 Rewrite `fcracker/environments.py` to load `pyproject.toml` (major-bound rule, URL and requires-python checks) and read locked direct-dependency versions from `uv.lock`; add `packaging` to dependencies; verify unit tests cover accepted forms (`~=X.Y`, `~=X.Y.Z`, `==`, `>=X.Y,<X+1`), rejected forms (`>=X.Y`, `<X`, `>=X.Y,<X+2`, URL), missing lock, and version reading
- [x] 1.2 Convert `environments/minimal` and `environments/data` to `pyproject.toml` (`numpy~=2.5`, `pandas~=3.1`) with committed `uv.lock`, removing `requirements.txt`; verify `uv lock --check` passes for both and `GET /environments` unit test shows locked versions

## 2. Locking and building

- [x] 2.1 Add `make lock-envs [ENV=name] [UPGRADE=1]` and a lock-freshness check in `make test`; verify `make test` fails after editing a dependency without relocking and passes after `make lock-envs`
- [x] 2.2 Change `scripts/build_envs.py` to check the lock, export the hashed requirements and install them with uv in the template (uv removed afterwards); verify `make build-envs` rebuilds both templates

## 3. Verification and docs

- [x] 3.1 Update the e2e pinned-version test to read versions from `uv.lock` and add a check that `uv` is absent in the sandbox; verify `make test-e2e` passes
- [ ] 3.2 Update the README Environments section and the wheel contents (pyproject.toml + uv.lock bundled); verify `make build` passes and the wheel lists both files per environment
