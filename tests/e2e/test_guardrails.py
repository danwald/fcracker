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
        "    pip = [sys.executable, '-m', 'pip', 'install', '--retries', '0', '--timeout=5']\n"
        "    cmd = pip + ['six']\n"
        "    return subprocess.run(cmd, capture_output=True, timeout=60).returncode\n"
    )
    body = await run(code, timeout_s=90)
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
    # AIDEV-NOTE: E2B's egress proxy accepts the TCP handshake then closes it; connect() works
    # even when blocked, so check whether any response bytes come back.
    code = (
        "import socket\n"
        "def main():\n"
        "    try:\n"
        "        s = socket.create_connection(('1.1.1.1', 80), timeout=5)\n"
        "        s.settimeout(5)\n"
        "        s.sendall(b'GET / HTTP/1.0\\r\\nHost: 1.1.1.1\\r\\n\\r\\n')\n"
        "        return s.recv(64).decode(errors='replace')\n"
        "    except OSError as exc:\n"
        "        return type(exc).__name__\n"
    )
    body = await run(code)
    assert body["status"] == "ok", body
    assert not body["result"].startswith("HTTP/"), body


async def test_no_dns(run: RunFn) -> None:
    code = "import socket\ndef main():\n    return socket.gethostbyname('pypi.org')\n"
    body = await run(code)
    assert body["status"] == "error" and body["error"]["type"] == "gaierror", body


async def test_no_state_between_calls(run: RunFn) -> None:
    write = "def main():\n    open('/tmp/marker', 'w').write('x')\n    return True\n"
    check = "import os\ndef main():\n    return os.path.exists('/tmp/marker')\n"
    assert (await run(write))["result"] is True
    body = await run(check)
    assert body["status"] == "ok" and body["result"] is False, body
