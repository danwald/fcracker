"""Sandbox backend interface. A backend only moves the job in and the outcome out, and enforces
the time limit; all isolation comes from the sandbox it drives."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol

from fcracker.environments import Environment

# Where the runner lives inside every sandbox image, and where a job's files go.
RUNNER_PATH = "/opt/fcracker/runner.py"
JOB_DIR = "/tmp/job"


@dataclass(frozen=True)
class Job:
    code: str
    entrypoint: str = "main"
    kwargs: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ExecResult:
    # Parsed result.json; None when the runner wrote none (killed, crashed, out of memory).
    outcome: dict[str, Any] | None
    stdout: str = ""
    stderr: str = ""
    timed_out: bool = False


class BackendUnavailable(RuntimeError):
    """No sandbox could be started (host at capacity, stack down); the code was not run."""


class SandboxBackend(Protocol):
    async def run(self, env: Environment, job: Job, timeout_s: int) -> ExecResult:
        """Run `job` in a fresh sandbox built from `env`, destroying it afterwards."""
        ...
