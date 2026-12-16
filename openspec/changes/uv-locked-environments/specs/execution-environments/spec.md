# Spec Delta

## MODIFIED Requirements

### Requirement: Declare environments as static library sets
The system SHALL define each environment by a directory `environments/<name>/` containing a uv project
(`pyproject.toml`) and its committed `uv.lock`, SHALL bake exactly the locked packages into the
environment's image at build time, and SHALL refuse to build an environment whose lock is out of date.

#### Scenario: Unpinned requirement rejected
- **WHEN** an environment's `pyproject.toml` lists a dependency with no upper bound, such as `numpy>=2.5`
- **THEN** the build fails naming the dependency and no image is published

#### Scenario: Stale lock rejected
- **WHEN** an environment's `pyproject.toml` changes and `uv.lock` was not regenerated
- **THEN** the build and the test suite fail naming the environment

### Requirement: No library installation at run time
The system SHALL NOT install libraries during a call; code can import only the Python standard library and
the environment's declared libraries (with their dependencies).

#### Scenario: Declared library importable
- **WHEN** code in an environment that declares `numpy` imports `numpy` and returns `numpy.__version__`
- **THEN** `result` equals the version of `numpy` in that environment's `uv.lock`

#### Scenario: Undeclared library unavailable
- **WHEN** code imports a library that the environment does not declare
- **THEN** `status` is `error` and `error.type` is `ModuleNotFoundError`

### Requirement: Build environments on demand
The system SHALL provide one command that builds every declared environment, or a named one, and leaves
unchanged environments as they are.

#### Scenario: Rebuild after a change
- **WHEN** an environment's `uv.lock` changes and the build command runs
- **THEN** that environment's image is rebuilt and the next call sees the new versions

### Requirement: List environments
The system SHALL expose `GET /environments` returning each declared environment's name and the locked
version of each of its direct dependencies.

#### Scenario: Listing
- **WHEN** a client calls `GET /environments`
- **THEN** the response lists every directory under `environments/` with its direct dependencies and their locked versions

## ADDED Requirements

### Requirement: Direct dependencies stay within one major version
The system SHALL accept a direct dependency only when its version range has a lower bound and excludes
the next major version, so updates within a lock refresh are limited to minor and patch releases.

#### Scenario: Minor range accepted
- **WHEN** an environment declares `numpy~=2.5`, `numpy==2.5.5` or `numpy>=2.5,<3`
- **THEN** the environment loads

#### Scenario: Major-crossing range rejected
- **WHEN** an environment declares `numpy>=2.5,<4`, `numpy<3` or a URL requirement
- **THEN** loading the environment fails naming the dependency

### Requirement: Refresh locks on demand
The system SHALL provide one command that regenerates the lock of every environment, or a named one,
within the declared ranges.

#### Scenario: Minor update picked up
- **WHEN** a newer minor release within an environment's declared range exists and the lock command runs
- **THEN** that environment's `uv.lock` records the newer version and no major version changes
