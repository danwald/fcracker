"""HTTP API: POST /run executes one function call; GET /environments lists library sets."""

from __future__ import annotations

from fastapi import FastAPI, HTTPException, Response
from pydantic import BaseModel

from fcracker import environments
from fcracker.backends.base import SandboxBackend
from fcracker.environments import Environment
from fcracker.models import RunRequest, RunResult, RunStatus
from fcracker.service import execute


class EnvironmentInfo(BaseModel):
    name: str
    packages: dict[str, str]


def create_app(backend: SandboxBackend, envs: dict[str, Environment] | None = None) -> FastAPI:
    # Environments are read once at startup: they are static and baked into sandbox images.
    known = environments.discover() if envs is None else envs
    app = FastAPI(title="fcracker", summary="Run Python function calls in Firecracker microVMs")

    @app.get("/environments")
    async def list_environments() -> list[EnvironmentInfo]:
        return [EnvironmentInfo(name=e.name, packages=e.packages) for e in known.values()]

    @app.post("/run", responses={404: {}, 503: {"model": RunResult}})
    async def run(req: RunRequest, response: Response) -> RunResult:
        env = known.get(req.environment)
        if env is None:
            raise HTTPException(404, f"unknown environment {req.environment!r}")
        result = await execute(backend, env, req)
        if result.status is RunStatus.UNAVAILABLE:
            response.status_code = 503
        return result

    return app
