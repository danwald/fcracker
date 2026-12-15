"""API contract tests against the local test double: scenarios needing no real isolation."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

import httpx
import pytest

from fcracker.api import create_app
from fcracker.environments import Environment
from tests.local_backend import LocalProcessBackend

ENVS = {
    "minimal": Environment(name="minimal", packages={}),
    "data": Environment(name="data", packages={"numpy": "2.5.5"}),
}


@pytest.fixture
def backend() -> LocalProcessBackend:
    return LocalProcessBackend()


@pytest.fixture
async def client(backend: LocalProcessBackend) -> AsyncIterator[httpx.AsyncClient]:
    app = create_app(backend, ENVS)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


async def run(client: httpx.AsyncClient, code: str, **fields: Any) -> httpx.Response:
    return await client.post("/run", json={"environment": "minimal", "code": code, **fields})


async def test_hello_world(client: httpx.AsyncClient) -> None:
    resp = await run(client, 'def main():\n    return "hello world"\n')
    assert resp.status_code == 200
    body = resp.json()
    assert (body["status"], body["result"]) == ("ok", "hello world")
    assert body["duration_ms"] >= 0


async def test_kwargs_round_trip(client: httpx.AsyncClient) -> None:
    code = 'def add(a, b):\n    return {"sum": a + b}\n'
    resp = await run(client, code, entrypoint="add", kwargs={"a": 2, "b": 3})
    assert resp.json()["result"] == {"sum": 5}


async def test_stdout_separate_from_result(client: httpx.AsyncClient) -> None:
    resp = await run(client, 'def main():\n    print("progress")\n    return 1\n')
    body = resp.json()
    assert "progress" in body["stdout"] and body["result"] == 1


async def test_exception(client: httpx.AsyncClient) -> None:
    body = (await run(client, 'def main():\n    raise ValueError("bad input")\n')).json()
    assert body["status"] == "error"
    assert (body["error"]["type"], body["error"]["message"]) == ("ValueError", "bad input")


async def test_missing_entrypoint(client: httpx.AsyncClient) -> None:
    body = (await run(client, "def main():\n    return 1\n", entrypoint="nope")).json()
    assert body["error"]["type"] == "EntrypointNotFound"


async def test_unserializable_result(client: httpx.AsyncClient) -> None:
    body = (await run(client, "def main():\n    return object()\n")).json()
    assert body["error"]["type"] == "ResultNotSerializable"


async def test_timeout(client: httpx.AsyncClient) -> None:
    body = (
        await run(client, "def main():\n    while True:\n        pass\n", timeout_s=1)
    ).json()
    assert body["status"] == "timeout"
    assert body["duration_ms"] < 3000


async def test_unknown_environment_404_without_sandbox(
    client: httpx.AsyncClient, backend: LocalProcessBackend
) -> None:
    resp = await run(client, "def main(): pass", environment="does-not-exist")
    assert resp.status_code == 404
    assert "does-not-exist" in resp.json()["detail"]
    assert backend.calls == 0


@pytest.mark.parametrize(
    "fields", [{"timeout_s": 0}, {"timeout_s": 301}, {"code": ""}, {"entrypoint": "a.b"}]
)
async def test_invalid_request_422_without_sandbox(
    client: httpx.AsyncClient, backend: LocalProcessBackend, fields: dict[str, Any]
) -> None:
    body = {"environment": "minimal", "code": "def main(): pass", **fields}
    resp = await client.post("/run", json=body)
    assert resp.status_code == 422
    assert backend.calls == 0


async def test_backend_unavailable_503() -> None:
    app = create_app(LocalProcessBackend(unavailable=True), ENVS)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        resp = await run(c, "def main(): pass")
    assert resp.status_code == 503
    assert resp.json()["status"] == "unavailable"


async def test_list_environments(client: httpx.AsyncClient) -> None:
    body = (await client.get("/environments")).json()
    assert body == [
        {"name": "minimal", "packages": {}},
        {"name": "data", "packages": {"numpy": "2.5.5"}},
    ]
