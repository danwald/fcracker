"""E2E fixtures: the real API with the E2B backend, talking to E2B Embed in the Lima VM.

Needs `make setup-e2b` and `make build-envs`; run via `make test-e2e` (loads .e2b/sdk.env).
"""

from __future__ import annotations

import os
from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Any

import httpx
import pytest

from fcracker.api import create_app
from fcracker.backends.e2b import E2BBackend

RunFn = Callable[..., Awaitable[dict[str, Any]]]


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    for item in items:
        if "tests/e2e/" in str(item.path).replace(os.sep, "/"):
            item.add_marker(pytest.mark.e2e)


@pytest.fixture
async def client() -> AsyncIterator[httpx.AsyncClient]:
    if not os.environ.get("E2B_API_KEY"):
        pytest.fail("E2B_API_KEY not set: run via `make test-e2e` after `make setup-e2b`")
    transport = httpx.ASGITransport(app=create_app(E2BBackend()))
    async with httpx.AsyncClient(transport=transport, base_url="http://e2e", timeout=120) as c:
        yield c


@pytest.fixture
def run(client: httpx.AsyncClient) -> RunFn:
    async def _run(code: str, environment: str = "minimal", **fields: Any) -> dict[str, Any]:
        body = {"environment": environment, "code": code, **fields}
        resp = await client.post("/run", json=body)
        assert resp.status_code == 200, resp.text
        result: dict[str, Any] = resp.json()
        return result

    return _run
