"""In-sandbox runner: call one function from caller-supplied code and record the outcome.

Usage: python runner.py <job_dir>

Lives in the fcracker package but is NEVER imported by the service: scripts/build_envs.py
bakes its bytes into each template at /opt/fcracker/runner.py (backends.base.RUNNER_PATH).

Reads <job_dir>/request.json ({"code", "entrypoint", "kwargs"}), writes the code to
<job_dir>/user_code.py, calls entrypoint(**kwargs) and writes <job_dir>/result.json:
    {"status": "ok", "result": <json value>}
    {"status": "error", "error": {"type", "message", "traceback"}}

The code's own stdout/stderr pass through untouched; only result.json carries the result, so
printed output can never be mistaken for it. Stdlib only: it runs in every environment.
"""

from __future__ import annotations

import importlib.util
import json
import sys
import traceback
from pathlib import Path
from types import TracebackType
from typing import Any

MODULE_NAME = "user_code"


def _user_traceback(exc: BaseException) -> str:
    # Drop the runner's own frames so the traceback starts in the caller's code.
    tb: TracebackType | None = exc.__traceback__
    while tb is not None and tb.tb_frame.f_code.co_filename == __file__:
        tb = tb.tb_next
    return "".join(traceback.format_exception(type(exc), exc, tb))


def _error(kind: str, message: str, tb: str = "") -> dict[str, Any]:
    return {"status": "error", "error": {"type": kind, "message": message, "traceback": tb}}


def run(job_dir: Path) -> dict[str, Any]:
    request = json.loads((job_dir / "request.json").read_text())
    code_path = job_dir / f"{MODULE_NAME}.py"
    code_path.write_text(request["code"])

    spec = importlib.util.spec_from_file_location(MODULE_NAME, code_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[MODULE_NAME] = module
    try:
        spec.loader.exec_module(module)
    except BaseException as exc:  # noqa: BLE001 - report anything the caller's code raises
        return _error(type(exc).__name__, str(exc), _user_traceback(exc))

    entrypoint = request.get("entrypoint") or "main"
    fn = getattr(module, entrypoint, None)
    if not callable(fn):
        return _error("EntrypointNotFound", f"no callable named {entrypoint!r} in the code")

    try:
        value = fn(**(request.get("kwargs") or {}))
    except BaseException as exc:  # noqa: BLE001
        return _error(type(exc).__name__, str(exc), _user_traceback(exc))

    try:
        json.dumps(value, allow_nan=False)
    except (TypeError, ValueError) as exc:
        return _error("ResultNotSerializable", str(exc))
    return {"status": "ok", "result": value}


def main() -> None:
    job_dir = Path(sys.argv[1])
    outcome = run(job_dir)
    (job_dir / "result.json").write_text(json.dumps(outcome, allow_nan=False))


if __name__ == "__main__":
    main()
