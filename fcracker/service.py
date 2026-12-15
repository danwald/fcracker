"""Turn a RunRequest into a RunResult using a sandbox backend."""

from __future__ import annotations

import time

from fcracker.backends.base import BackendUnavailable, ExecResult, Job, SandboxBackend
from fcracker.environments import Environment
from fcracker.models import RunError, RunRequest, RunResult, RunStatus


def _from_exec(res: ExecResult) -> RunResult:
    if res.timed_out:
        return RunResult(status=RunStatus.TIMEOUT, stdout=res.stdout, stderr=res.stderr)
    out = res.outcome
    if out is None or out.get("status") not in ("ok", "error"):
        err = RunError(type="RunnerCrashed", message="the sandboxed process produced no result")
        return RunResult(
            status=RunStatus.ERROR, error=err, stdout=res.stdout, stderr=res.stderr
        )
    if out["status"] == "ok":
        return RunResult(
            status=RunStatus.OK, result=out.get("result"), stdout=res.stdout, stderr=res.stderr
        )
    return RunResult(
        status=RunStatus.ERROR,
        error=RunError.model_validate(out.get("error") or {}),
        stdout=res.stdout,
        stderr=res.stderr,
    )


async def execute(backend: SandboxBackend, env: Environment, req: RunRequest) -> RunResult:
    job = Job(code=req.code, entrypoint=req.entrypoint, kwargs=req.kwargs)
    start = time.perf_counter()
    try:
        res = await backend.run(env, job, req.timeout_s)
    except BackendUnavailable as exc:
        result = RunResult(
            status=RunStatus.UNAVAILABLE, error=RunError(type="Unavailable", message=str(exc))
        )
    else:
        result = _from_exec(res)
    result.duration_ms = int((time.perf_counter() - start) * 1000)
    return result
