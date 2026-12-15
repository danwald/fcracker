"""Test double: runs the real runner in a local subprocess. NO isolation; unit tests only."""

from __future__ import annotations

import asyncio
import json
import sys
import tempfile
from dataclasses import asdict
from importlib.resources import files
from pathlib import Path

from fcracker.backends.base import BackendUnavailable, ExecResult, Job
from fcracker.environments import Environment

RUNNER = Path(str(files("fcracker").joinpath("runner.py")))


class LocalProcessBackend:
    def __init__(self, unavailable: bool = False) -> None:
        self.unavailable = unavailable
        self.calls = 0

    async def run(self, env: Environment, job: Job, timeout_s: int) -> ExecResult:
        self.calls += 1
        if self.unavailable:
            raise BackendUnavailable("sandbox host at capacity")
        with tempfile.TemporaryDirectory() as tmp:
            job_dir = Path(tmp)
            (job_dir / "request.json").write_text(json.dumps(asdict(job)))
            proc = await asyncio.create_subprocess_exec(
                sys.executable,
                str(RUNNER),
                str(job_dir),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            try:
                out, err = await asyncio.wait_for(proc.communicate(), timeout_s)
            except TimeoutError:
                proc.kill()
                await proc.wait()
                return ExecResult(outcome=None, timed_out=True)
            result_file = job_dir / "result.json"
            outcome = json.loads(result_file.read_text()) if result_file.exists() else None
            return ExecResult(outcome=outcome, stdout=out.decode(), stderr=err.decode())
