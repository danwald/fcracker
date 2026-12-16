# execution-environments Specification

## Purpose

Define which Python libraries caller code may use as named, static environments that are declared in the
repository and fixed at build time, so the set of importable libraries is reviewed and reproducible.

## Requirements

### Requirement: Declare environments as static library sets
The system SHALL define each environment by a directory `environments/<name>/` containing a
`requirements.txt` of exact (`==`) version pins, and SHALL bake those libraries into the environment's
image at build time.

#### Scenario: Unpinned requirement rejected
- **WHEN** an environment's `requirements.txt` lists a package without an exact `==` version
- **THEN** the build fails naming the package and no image is published

### Requirement: No library installation at run time
The system SHALL NOT install libraries during a call; code can import only the Python standard library and
the environment's declared libraries (with their dependencies).

#### Scenario: Declared library importable
- **WHEN** code in an environment that declares `numpy` imports `numpy` and returns `numpy.__version__`
- **THEN** `result` equals the version pinned in that environment's `requirements.txt`

#### Scenario: Undeclared library unavailable
- **WHEN** code imports a library that the environment does not declare
- **THEN** `status` is `error` and `error.type` is `ModuleNotFoundError`

### Requirement: Build environments on demand
The system SHALL provide one command that builds every declared environment, or a named one, and leaves
unchanged environments as they are.

#### Scenario: Rebuild after a change
- **WHEN** a pin in `environments/<name>/requirements.txt` changes and the build command runs
- **THEN** that environment's image is rebuilt and the next call sees the new version

### Requirement: List environments
The system SHALL expose `GET /environments` returning each declared environment's name and its pinned
libraries.

#### Scenario: Listing
- **WHEN** a client calls `GET /environments`
- **THEN** the response lists every directory under `environments/` with its pinned libraries
