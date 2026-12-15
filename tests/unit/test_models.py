from __future__ import annotations

import pytest
from pydantic import ValidationError

from fcracker.models import RunRequest


def test_defaults() -> None:
    req = RunRequest(environment="minimal", code="def main(): pass")
    assert (req.entrypoint, req.kwargs, req.timeout_s) == ("main", {}, 30)


@pytest.mark.parametrize("timeout_s", [0, -1, 301])
def test_timeout_out_of_range(timeout_s: int) -> None:
    with pytest.raises(ValidationError):
        RunRequest(environment="minimal", code="x", timeout_s=timeout_s)


@pytest.mark.parametrize("timeout_s", [1, 300])
def test_timeout_bounds_inclusive(timeout_s: int) -> None:
    assert (
        RunRequest(environment="minimal", code="x", timeout_s=timeout_s).timeout_s == timeout_s
    )


@pytest.mark.parametrize("entrypoint", ["", "1abc", "a.b", "a b"])
def test_entrypoint_must_be_identifier(entrypoint: str) -> None:
    with pytest.raises(ValidationError):
        RunRequest(environment="minimal", code="x", entrypoint=entrypoint)


def test_empty_code_rejected() -> None:
    with pytest.raises(ValidationError):
        RunRequest(environment="minimal", code="")
