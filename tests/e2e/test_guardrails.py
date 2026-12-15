"""Guardrails through the real stack: allowlist, errors, time limit, network, isolation."""

from __future__ import annotations

import time

import pytest

from tests.e2e.conftest import RunFn

# Sandbox create + teardown on this nested-virt host; generous so the test is about the limit.
OVERHEAD_S = 20


@pytest.mark.parametrize(
    ("environment", "module"), [("minimal", "numpy"), ("data", "requests")]
)
async def test_undeclared_library_unavailable(
    run: RunFn, environment: str, module: str
) -> None:
    body = await run(f"import {module}\ndef main():\n    return 1\n", environment=environment)
    assert body["status"] == "error" and body["error"]["type"] == "ModuleNotFoundError", body


async def test_no_pip_at_runtime(run: RunFn) -> None:
    code = (
        "import subprocess, sys\n"
        "def main():\n"
        "    p = subprocess.run([sys.executable, '-m', 'pip', 'install', 'six'],\n"
        "                       capture_output=True, text=True, timeout=30)\n"
        "    return p.returncode\n"
    )
    body = await run(code, timeout_s=60)
    assert body["status"] == "ok" and body["result"] != 0, body


async def test_exception_reported(run: RunFn) -> None:
    body = await run('def main():\n    raise ValueError("bad input")\n')
    assert body["status"] == "error", body
    assert (body["error"]["type"], body["error"]["message"]) == ("ValueError", "bad input")


async def test_infinite_loop_times_out(run: RunFn) -> None:
    start = time.monotonic()
    body = await run("def main():\n    while True:\n        pass\n", timeout_s=3)
    elapsed = time.monotonic() - start
    assert body["status"] == "timeout", body
    assert elapsed < 3 + OVERHEAD_S, elapsed


async def test_no_network(run: RunFn) -> None:
    code = (
        "import socket\n"
        "def main():\n"
        "    socket.create_connection(('1.1.1.1', 443), timeout=5)\n"
        "    return 'connected'\n"
    )
    body = await run(code)
    assert body["status"] == "error", body


async def test_no_state_between_calls(run: RunFn) -> None:
    write = "def main():\n    open('/tmp/marker', 'w').write('x')\n    return True\n"
    check = "import os\ndef main():\n    return os.path.exists('/tmp/marker')\n"
    assert (await run(write))["result"] is True
    body = await run(check)
    assert body["status"] == "ok" and body["result"] is False, body
