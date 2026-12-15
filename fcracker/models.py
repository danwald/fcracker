"""Request and result shapes of the /run contract (see specs/code-execution)."""

from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field

MIN_TIMEOUT_S = 1
MAX_TIMEOUT_S = 300


class RunRequest(BaseModel):
    environment: str = Field(min_length=1, examples=["minimal"])
    code: str = Field(min_length=1, examples=['def main():\n    return "hello world"\n'])
    entrypoint: str = Field(default="main", pattern=r"^[A-Za-z_][A-Za-z0-9_]*$")
    kwargs: dict[str, Any] = Field(default_factory=dict)
    timeout_s: int = Field(default=30, ge=MIN_TIMEOUT_S, le=MAX_TIMEOUT_S)


class RunStatus(StrEnum):
    OK = "ok"
    ERROR = "error"
    TIMEOUT = "timeout"
    UNAVAILABLE = "unavailable"


class RunError(BaseModel):
    type: str
    message: str
    traceback: str = ""


class RunResult(BaseModel):
    status: RunStatus
    result: Any = None
    error: RunError | None = None
    stdout: str = ""
    stderr: str = ""
    duration_ms: int = 0
