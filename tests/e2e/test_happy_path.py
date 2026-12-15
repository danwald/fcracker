"""Happy paths through the real stack: API -> E2B Embed -> Firecracker microVM."""

from __future__ import annotations

from fcracker import environments
from tests.e2e.conftest import RunFn

DATA_PINS = environments.discover()["data"].packages


async def test_hello_world(run: RunFn) -> None:
    body = await run('def main():\n    return "hello world"\n')
    assert (body["status"], body["result"]) == ("ok", "hello world"), body


async def test_kwargs_round_trip(run: RunFn) -> None:
    code = 'def add(a, b):\n    return {"sum": a + b}\n'
    body = await run(code, entrypoint="add", kwargs={"a": 2, "b": 3})
    assert body["result"] == {"sum": 5}, body


async def test_print_captured_separately(run: RunFn) -> None:
    body = await run('def main():\n    print("progress")\n    return 1\n')
    assert body["result"] == 1 and "progress" in body["stdout"], body


async def test_runs_in_firecracker_guest_kernel(run: RunFn) -> None:
    # The Lima VM runs Linux 7.0; E2B's pinned guest kernel is 6.1.x, so 6.1 proves a microVM.
    body = await run("import platform\ndef main():\n    return platform.release()\n")
    assert body["status"] == "ok" and body["result"].startswith("6.1."), body


async def test_minimal_stdlib(run: RunFn) -> None:
    code = (
        "import json, statistics\n"
        "def main(xs):\n"
        "    return json.loads(json.dumps({'mean': statistics.mean(xs)}))\n"
    )
    body = await run(code, kwargs={"xs": [1, 2, 3, 4]})
    assert body["result"] == {"mean": 2.5}, body


async def test_data_libraries_match_pins(run: RunFn) -> None:
    code = (
        "import numpy, pandas\n"
        "def main():\n"
        "    return {'numpy': numpy.__version__, 'pandas': pandas.__version__}\n"
    )
    body = await run(code, environment="data")
    assert body["result"] == {"numpy": DATA_PINS["numpy"], "pandas": DATA_PINS["pandas"]}, body


async def test_data_libraries_compute(run: RunFn) -> None:
    code = (
        "import pandas as pd\n"
        "def main(rows):\n"
        "    df = pd.DataFrame(rows)\n"
        "    return df.groupby('k')['v'].sum().to_dict()\n"
    )
    rows = [{"k": "a", "v": 1}, {"k": "b", "v": 2}, {"k": "a", "v": 3}]
    body = await run(code, environment="data", kwargs={"rows": rows})
    assert body["result"] == {"a": 4, "b": 2}, body
