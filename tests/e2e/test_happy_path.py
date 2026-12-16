"""Happy paths through the real stack: API -> E2B Embed -> Firecracker microVM."""

from __future__ import annotations

import tomllib

from fcracker import environments
from tests.e2e.conftest import RunFn


def locked(env: str) -> dict[str, str]:
    """Every package version in the environment's uv.lock, transitive ones included."""
    lock = tomllib.loads((environments.ENVIRONMENTS_DIR / env / "uv.lock").read_text())
    return {p["name"]: p["version"] for p in lock["package"] if "registry" in p["source"]}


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


async def test_sandbox_python_version(run: RunFn) -> None:
    code = "import sys\ndef main():\n    return list(sys.version_info[:2])\n"
    expected = [int(x) for x in environments.PYTHON_VERSION.split(".")]
    for env in ("minimal", "data"):
        body = await run(code, environment=env)
        assert body["result"] == expected, (env, body)


async def test_minimal_stdlib(run: RunFn) -> None:
    code = (
        "import json, statistics\n"
        "def main(xs):\n"
        "    return json.loads(json.dumps({'mean': statistics.mean(xs)}))\n"
    )
    body = await run(code, kwargs={"xs": [1, 2, 3, 4]})
    assert body["result"] == {"mean": 2.5}, body


async def test_data_packages_match_lock(run: RunFn) -> None:
    # Transitive dependencies (python-dateutil, tzdata, ...) must match the lock too.
    code = (
        "from importlib.metadata import distributions\n"
        "def main():\n"
        "    return {d.metadata['Name'].lower(): d.version for d in distributions()}\n"
    )
    body = await run(code, environment="data")
    assert body["status"] == "ok", body
    installed = body["result"]
    for name, version in locked("data").items():
        assert installed.get(name) == version, (name, version, installed.get(name))
    assert "uv" not in installed, "uv must be removed from the template after installing"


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


async def test_data_scikit_learn_trains_model(run: RunFn) -> None:
    code = (
        "from sklearn.datasets import load_iris\n"
        "from sklearn.linear_model import LogisticRegression\n"
        "from sklearn.model_selection import train_test_split\n"
        "def main(seed):\n"
        "    X, y = load_iris(return_X_y=True)\n"
        "    Xtr, Xte, ytr, yte = train_test_split(X, y, random_state=seed, stratify=y)\n"
        "    model = LogisticRegression(max_iter=500).fit(Xtr, ytr)\n"
        "    return {'accuracy': round(model.score(Xte, yte), 3), 'n_test': len(yte)}\n"
    )
    body = await run(code, environment="data", kwargs={"seed": 0}, timeout_s=60)
    assert body["status"] == "ok", body
    assert body["result"]["n_test"] == 38 and body["result"]["accuracy"] >= 0.9, body
