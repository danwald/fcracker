"""Execution environments: named, static library sets declared under environments/<name>/.

Each environment is a uv project: a pyproject.toml whose direct dependencies stay within one
major version, plus a committed uv.lock that pins every package with hashes. The locked packages
are baked into the environment's sandbox template at build time, never installed per call (see
specs/execution-environments). The service reads uv.lock directly; it never runs uv.
"""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from packaging.requirements import InvalidRequirement, Requirement
from packaging.specifiers import SpecifierSet
from packaging.utils import canonicalize_name
from packaging.version import Version

_PACKAGE_DIR = Path(__file__).resolve().parent
# AIDEV-NOTE: wheel bundles environments/ as fcracker/_environments (pyproject force-include);
# a source checkout has no bundle and reads the repo's environments/ directly.
_BUNDLED_DIR = _PACKAGE_DIR / "_environments"
_SOURCE_DIR = _PACKAGE_DIR.parent / "environments"
ENVIRONMENTS_DIR = _BUNDLED_DIR if _BUNDLED_DIR.is_dir() else _SOURCE_DIR
TEMPLATE_PREFIX = "fcracker-"
# Every template runs this Python; an environment's requires-python must allow it.
PYTHON_VERSION = "3.12"

_NAME = re.compile(r"^[a-z0-9][a-z0-9-]*$")
_LOWER_BOUND_OPS = ("==", "~=", ">=")


class InvalidEnvironment(ValueError):
    """An environment directory is malformed (name, dependency range, or lock)."""


@dataclass(frozen=True)
class Environment:
    name: str
    packages: dict[str, str]  # direct dependency -> locked version
    directory: Path = field(default=Path("."), compare=False)
    dependencies: tuple[str, ...] = ()  # as declared in pyproject.toml

    @property
    def template(self) -> str:
        return f"{TEMPLATE_PREFIX}{self.name}"

    @property
    def pins(self) -> list[str]:
        return [f"{pkg}=={ver}" for pkg, ver in self.packages.items()]


def check_dependency(spec: str, source: str = "pyproject.toml") -> Requirement:
    """Accept only ranges with a lower bound that exclude the next major version."""
    try:
        req = Requirement(spec)
    except InvalidRequirement as exc:
        raise InvalidEnvironment(
            f"{source}: {spec!r} is not a valid requirement: {exc}"
        ) from exc
    if req.url:
        raise InvalidEnvironment(f"{source}: {spec!r} must come from the index, not a URL")
    lows = [Version(s.version) for s in req.specifier if s.operator in _LOWER_BOUND_OPS]
    if not lows:
        raise InvalidEnvironment(
            f"{source}: {spec!r} needs a lower bound (use ~=X.Y, ==X.Y.Z or >=X.Y,<X+1)"
        )
    major = max(lows).major
    # AIDEV-NOTE: the whole "minor updates only" policy is this check (execution-environments).
    if req.specifier.contains(f"{major + 1}.0", prereleases=True):
        raise InvalidEnvironment(
            f"{source}: {spec!r} allows major version {major + 1}; "
            f"stay within {major}.x (use ~=X.Y, ==X.Y.Z or >=X.Y,<{major + 1})"
        )
    return req


def _locked_versions(lock: dict[str, Any], names: list[str], source: str) -> dict[str, str]:
    by_name = {canonicalize_name(p["name"]): p for p in lock.get("package", [])}
    versions: dict[str, str] = {}
    for name in names:
        pkg = by_name.get(canonicalize_name(name))
        if pkg is None or "version" not in pkg:
            raise InvalidEnvironment(f"{source}: {name!r} is not locked; run `make lock-envs`")
        versions[name] = pkg["version"]
    return versions


def load(directory: Path) -> Environment:
    name = directory.name
    if not _NAME.match(name):
        raise InvalidEnvironment(f"environment name {name!r} must match {_NAME.pattern}")
    pyproject_path = directory / "pyproject.toml"
    lock_path = directory / "uv.lock"
    if not pyproject_path.is_file():
        raise InvalidEnvironment(f"{directory}: missing pyproject.toml")
    if not lock_path.is_file():
        raise InvalidEnvironment(
            f"{directory}: missing uv.lock; run `make lock-envs ENV={name}`"
        )

    project = tomllib.loads(pyproject_path.read_text()).get("project", {})
    requires_python = project.get("requires-python", "")
    if not SpecifierSet(requires_python).contains(f"{PYTHON_VERSION}.0"):
        raise InvalidEnvironment(
            f"{pyproject_path}: requires-python {requires_python!r} must allow {PYTHON_VERSION}"
        )
    declared = tuple(project.get("dependencies", []))
    reqs = [check_dependency(d, str(pyproject_path)) for d in declared]

    lock = tomllib.loads(lock_path.read_text())
    packages = _locked_versions(lock, [r.name for r in reqs], str(lock_path))
    return Environment(name=name, packages=packages, directory=directory, dependencies=declared)


def discover(root: Path = ENVIRONMENTS_DIR) -> dict[str, Environment]:
    if not root.is_dir():
        return {}
    return {d.name: load(d) for d in sorted(root.iterdir()) if d.is_dir()}
