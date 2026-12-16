# Tasks

## 1. Sandboxes

- [ ] 1.1 Set `PYTHON_VERSION = "3.15"`, move both environments to `requires-python = ">=3.15,<3.16"`, re-lock, and update unit tests; verify `make test` passes and both locks resolve 3.15 wheels
- [ ] 1.2 Rebuild both templates and add an e2e check that the sandbox runs Python 3.15; verify `make build-envs` and `make test-e2e` pass

## 2. Service

- [ ] 2.1 Move the package to Python 3.15 (`requires-python`, classifiers, ruff target, mypy version, `.python-version`, `uv.lock`); verify `make test` and `make build` pass on 3.15
- [ ] 2.2 Update README Python references; verify no 3.12 references remain outside archives and locks
