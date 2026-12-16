# code-execution Specification

## Purpose

Run one caller-supplied Python function per request inside an isolated, time-boxed microVM and return its
result, so untrusted code never executes in the service's own process or on its host.

## Requirements

### Requirement: Run a function call
The system SHALL accept a request with `environment`, `code`, `entrypoint` (default `main`), `kwargs`
(JSON object, default empty) and `timeout_s`, call `entrypoint(**kwargs)` from `code` inside the chosen
environment, and respond with `status` `ok` and the JSON-encoded return value in `result`.

#### Scenario: Hello world
- **WHEN** a client posts code `def main(): return "hello world"` to `/run`
- **THEN** the response is 200 with `status` `ok` and `result` `"hello world"`

#### Scenario: Keyword arguments round-trip
- **WHEN** a client posts code `def add(a, b): return {"sum": a + b}` with entrypoint `add` and kwargs `{"a": 2, "b": 3}`
- **THEN** `result` is `{"sum": 5}`

### Requirement: Capture output separately from the result
The system SHALL return the code's standard output and standard error as `stdout` and `stderr`, separate
from `result`, and report `duration_ms`.

#### Scenario: Printed output
- **WHEN** the code prints `progress` and returns `1`
- **THEN** `stdout` contains `progress` and `result` is `1`

### Requirement: Report errors in the caller's code
The system SHALL respond with `status` `error` and an `error` object containing the exception `type`,
`message` and `traceback` when loading the code or calling the entrypoint raises, when the entrypoint does
not exist, or when the return value is not JSON-serializable.

#### Scenario: Exception raised
- **WHEN** the entrypoint raises `ValueError("bad input")`
- **THEN** `status` is `error`, `error.type` is `ValueError` and `error.message` is `bad input`

#### Scenario: Missing entrypoint
- **WHEN** the requested entrypoint is not defined in the code
- **THEN** `status` is `error` and `error.type` is `EntrypointNotFound`

#### Scenario: Unserializable return value
- **WHEN** the entrypoint returns an object that is not JSON-serializable
- **THEN** `status` is `error` and `error.type` is `ResultNotSerializable`

### Requirement: Enforce a time limit
The system SHALL stop a call that exceeds `timeout_s` (1 to 300 seconds, default 30), respond with `status`
`timeout`, and release the sandbox.

#### Scenario: Infinite loop
- **WHEN** the code runs `while True: pass` with `timeout_s` 3
- **THEN** the response arrives within about 3 seconds plus sandbox overhead with `status` `timeout`

### Requirement: Isolate every call
The system SHALL run each call in a new sandbox that shares no state with other calls and is destroyed
when the call ends, whatever its outcome.

#### Scenario: No state carried between calls
- **WHEN** one call writes `/tmp/marker` and a second call checks for it
- **THEN** the second call does not find the file

### Requirement: No network access from the code
The system SHALL run caller code without internet access.

#### Scenario: Outbound request blocked
- **WHEN** the code tries to open a TCP connection to an internet host
- **THEN** the attempt fails and the failure is reported in the result, not as a successful connection

### Requirement: Validate requests
The system SHALL reject a request with HTTP 422 when a field is missing or invalid, and with HTTP 404 when
the environment does not exist, without starting a sandbox.

#### Scenario: Unknown environment
- **WHEN** a client posts with environment `does-not-exist`
- **THEN** the response is 404 naming the environment

#### Scenario: Timeout out of range
- **WHEN** a client posts with `timeout_s` 0
- **THEN** the response is 422

### Requirement: Report backend unavailability
The system SHALL respond with HTTP 503 and `status` `unavailable` when no sandbox can be started, for
example because the sandbox host is at capacity.

#### Scenario: Sandbox host at capacity
- **WHEN** the backend refuses to start a sandbox
- **THEN** the response is 503 and the caller's code was not run
