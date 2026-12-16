from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from fcracker.environments import InvalidEnvironment, check_dependency, discover

DATA_LOCK = Path(__file__).resolve().parents[2] / "environments" / "data" / "uv.lock"


def make_env(
    root: Path, name: str, deps: list[str], locked: dict[str, str] | None = None
) -> Path:
    env = root / name
    env.mkdir()
    dep_list = ", ".join(f'"{d}"' for d in deps)
    (env / "pyproject.toml").write_text(
        f'[project]\nname = "fcracker-env-{name}"\nversion = "0.0.0"\n'
        f'requires-python = ">=3.15,<3.16"\ndependencies = [{dep_list}]\n'
    )
    packages = "".join(
        f'[[package]]\nname = "{n}"\nversion = "{v}"\n\n' for n, v in (locked or {}).items()
    )
    (env / "uv.lock").write_text(f"version = 1\n\n{packages}")
    return env


def test_repo_environments_load_locked_versions() -> None:
    envs = discover()
    assert envs["minimal"].packages == {}
    assert set(envs["data"].packages) == {"numpy", "pandas", "scikit-learn"}
    assert envs["data"].packages["numpy"].startswith("2.")
    assert envs["data"].template == "fcracker-data"
    assert envs["data"].dependencies == ("numpy~=2.5", "pandas~=3.1", "scikit-learn~=1.10")


@pytest.mark.parametrize(
    "spec", ["numpy~=2.5", "numpy~=2.5.1", "numpy==2.5.5", "numpy>=2.5,<3", "numpy[x]~=2.5"]
)
def test_minor_ranges_accepted(spec: str) -> None:
    assert check_dependency(spec).name == "numpy"


@pytest.mark.parametrize(
    ("spec", "reason"),
    [
        ("numpy", "lower bound"),
        ("numpy<3", "lower bound"),
        ("numpy>=2.5", "major version 3"),
        ("numpy>=2.5,<4", "major version 3"),
        ("numpy~=2", "not a valid requirement"),  # PEP 440: ~= needs two parts
        ("numpy @ https://example.com/numpy.whl", "URL"),
        ("not a requirement!", "not a valid requirement"),
    ],
)
def test_major_crossing_or_unbounded_rejected(spec: str, reason: str) -> None:
    with pytest.raises(InvalidEnvironment, match=reason):
        check_dependency(spec)


def test_locked_version_reported(tmp_path: Path) -> None:
    make_env(tmp_path, "e", ["NumPy~=2.5"], {"numpy": "2.5.9"})
    assert discover(tmp_path)["e"].packages == {"NumPy": "2.5.9"}


def test_dependency_missing_from_lock(tmp_path: Path) -> None:
    make_env(tmp_path, "e", ["numpy~=2.5"])
    with pytest.raises(InvalidEnvironment, match="not locked"):
        discover(tmp_path)


def test_missing_lock(tmp_path: Path) -> None:
    (make_env(tmp_path, "e", []) / "uv.lock").unlink()
    with pytest.raises(InvalidEnvironment, match="missing uv.lock"):
        discover(tmp_path)


def test_requires_python_must_allow_template_python(tmp_path: Path) -> None:
    env = make_env(tmp_path, "e", [])
    text = (env / "pyproject.toml").read_text().replace(">=3.15,<3.16", ">=3.16")
    (env / "pyproject.toml").write_text(text)
    with pytest.raises(InvalidEnvironment, match="requires-python"):
        discover(tmp_path)


def test_discover_skips_files_and_validates_names(tmp_path: Path) -> None:
    (tmp_path / "README.md").write_text("not an environment")
    make_env(tmp_path, "ok-env", [])
    assert list(discover(tmp_path)) == ["ok-env"]
    (tmp_path / "Bad_Name").mkdir()
    with pytest.raises(InvalidEnvironment, match="Bad_Name"):
        discover(tmp_path)


def test_missing_root_means_no_environments(tmp_path: Path) -> None:
    assert discover(tmp_path / "nope") == {}


@pytest.mark.parametrize("name", ["minimal", "data"])
def test_repo_locks_are_current(name: str) -> None:
    env_dir = DATA_LOCK.parents[1] / name
    proc = subprocess.run(
        ["uv", "lock", "--check", "--project", str(env_dir)], capture_output=True, text=True
    )
    assert proc.returncode == 0, f"{name}: run `make lock-envs ENV={name}`\n{proc.stderr}"
