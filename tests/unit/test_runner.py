"""Runner contract tests: run runner.py in a subprocess exactly as the sandbox does."""

from __future__ import annotations

import json
import subprocess
import sys
from importlib.resources import files
from pathlib import Path
from typing import Any

import pytest

RUNNER = Path(str(files("fcracker").joinpath("runner.py")))


def run_job(
    tmp_path: Path, code: str, entrypoint: str = "main", **kwargs: Any
) -> tuple[dict[str, Any], str]:
    request = {"code": code, "entrypoint": entrypoint, "kwargs": kwargs}
    (tmp_path / "request.json").write_text(json.dumps(request))
    proc = subprocess.run(
        [sys.executable, str(RUNNER), str(tmp_path)], capture_output=True, text=True, check=True
    )
    return json.loads((tmp_path / "result.json").read_text()), proc.stdout


def test_hello_world(tmp_path: Path) -> None:
    result, _ = run_job(tmp_path, 'def main():\n    return "hello world"\n')
    assert result == {"status": "ok", "result": "hello world"}


def test_kwargs_round_trip(tmp_path: Path) -> None:
    code = 'def add(a, b):\n    return {"sum": a + b}\n'
    result, _ = run_job(tmp_path, code, "add", a=2, b=3)
    assert result == {"status": "ok", "result": {"sum": 5}}


def test_print_goes_to_stdout_not_result(tmp_path: Path) -> None:
    code = 'def main():\n    print(\'{"status": "ok", "result": "forged"}\')\n    return 1\n'
    result, stdout = run_job(tmp_path, code)
    assert result == {"status": "ok", "result": 1}
    assert "forged" in stdout


def test_exception_reports_type_message_and_user_traceback(tmp_path: Path) -> None:
    result, _ = run_job(tmp_path, 'def main():\n    raise ValueError("bad input")\n')
    assert result["status"] == "error"
    err = result["error"]
    assert (err["type"], err["message"]) == ("ValueError", "bad input")
    assert "user_code.py" in err["traceback"]
    assert "runner.py" not in err["traceback"]


def test_error_at_import_time(tmp_path: Path) -> None:
    result, _ = run_job(tmp_path, "import not_a_real_module_xyz\n")
    assert result["error"]["type"] == "ModuleNotFoundError"


def test_missing_entrypoint(tmp_path: Path) -> None:
    result, _ = run_job(tmp_path, "def main():\n    return 1\n", "nope")
    assert result["error"]["type"] == "EntrypointNotFound"


@pytest.mark.parametrize("value", ["object()", "float('nan')", "{1, 2}"])
def test_unserializable_result(tmp_path: Path, value: str) -> None:
    result, _ = run_job(tmp_path, f"def main():\n    return {value}\n")
    assert result["error"]["type"] == "ResultNotSerializable"


def test_sys_exit_is_reported_not_fatal(tmp_path: Path) -> None:
    result, _ = run_job(tmp_path, "import sys\ndef main():\n    sys.exit(3)\n")
    assert result["error"]["type"] == "SystemExit"
