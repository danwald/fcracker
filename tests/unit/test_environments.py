from __future__ import annotations

from pathlib import Path

import pytest

from fcracker import environments
from fcracker.environments import InvalidEnvironment, discover, parse_requirements


def test_repo_environments_load() -> None:
    envs = discover()
    assert envs["minimal"].packages == {}
    assert set(envs["data"].packages) == {"numpy", "pandas"}
    assert envs["data"].template == "fcracker-data"


def test_parse_pins_and_comments() -> None:
    text = "# comment\nnumpy==2.5.5  # inline\n\nrequests[socks]==2.32.0\n"
    assert parse_requirements(text) == {"numpy": "2.5.5", "requests[socks]": "2.32.0"}


@pytest.mark.parametrize(
    "line", ["numpy", "numpy>=2", "numpy~=2.5", "-r other.txt", "git+https://x"]
)
def test_unpinned_requirement_rejected(line: str) -> None:
    with pytest.raises(InvalidEnvironment, match="pinned exactly"):
        parse_requirements(line)


def test_discover_skips_files_and_validates_names(tmp_path: Path) -> None:
    (tmp_path / "README.md").write_text("not an environment")
    (tmp_path / "ok-env").mkdir()
    assert list(discover(tmp_path)) == ["ok-env"]
    (tmp_path / "Bad_Name").mkdir()
    with pytest.raises(InvalidEnvironment, match="Bad_Name"):
        discover(tmp_path)


def test_missing_root_means_no_environments(tmp_path: Path) -> None:
    assert discover(tmp_path / "nope") == {}


def test_pins_round_trip() -> None:
    env = environments.Environment(name="x", packages={"numpy": "2.5.5"})
    assert env.pins == ["numpy==2.5.5"]
