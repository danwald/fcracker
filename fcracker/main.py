"""ASGI entry point wired to the E2B backend: `uvicorn fcracker.main:app`."""

from __future__ import annotations

from fcracker.api import create_app
from fcracker.backends.e2b import E2BBackend

app = create_app(E2BBackend())
