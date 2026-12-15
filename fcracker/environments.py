"""Execution environments: named, static library sets declared under environments/<name>/.

Each environment is a directory holding a requirements.txt of exact `name==version` pins. The
libraries are baked into the environment's sandbox template at build time, never installed per
call (see specs/execution-environments).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

_PACKAGE_DIR = Path(__file__).resolve().parent
# AIDEV-NOTE: wheel bundles environments/ as fcracker/_environments (pyproject force-include);
# a source checkout has no bundle and reads the repo's environments/ directly.
_BUNDLED_DIR = _PACKAGE_DIR / "_environments"
_SOURCE_DIR = _PACKAGE_DIR.parent / "environments"
ENVIRONMENTS_DIR = _BUNDLED_DIR if _BUNDLED_DIR.is_dir() else _SOURCE_DIR
TEMPLATE_PREFIX = "fcracker-"

_NAME = re.compile(r"^[a-z0-9][a-z0-9-]*$")
_PIN = re.compile(r"^([A-Za-z0-9][A-Za-z0-9._-]*)(\[[A-Za-z0-9,._-]+\])?==([A-Za-z0-9.+!_-]+)$")


class InvalidEnvironment(ValueError):
    """An environment directory is malformed (bad name or unpinned requirement)."""


@dataclass(frozen=True)
class Environment:
    name: str
    packages: dict[str, str]  # name -> pinned version

    @property
    def template(self) -> str:
        return f"{TEMPLATE_PREFIX}{self.name}"

    @property
    def pins(self) -> list[str]:
        return [f"{pkg}=={ver}" for pkg, ver in self.packages.items()]


def parse_requirements(text: str, source: str = "requirements.txt") -> dict[str, str]:
    packages: dict[str, str] = {}
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        match = _PIN.match(line)
        if not match:
            raise InvalidEnvironment(
                f"{source}:{lineno}: {line!r} must be pinned exactly as name==version"
            )
        packages[match.group(1) + (match.group(2) or "")] = match.group(3)
    return packages


def load(directory: Path) -> Environment:
    name = directory.name
    if not _NAME.match(name):
        raise InvalidEnvironment(f"environment name {name!r} must match {_NAME.pattern}")
    req = directory / "requirements.txt"
    text = req.read_text() if req.exists() else ""
    return Environment(name=name, packages=parse_requirements(text, str(req)))


def discover(root: Path = ENVIRONMENTS_DIR) -> dict[str, Environment]:
    if not root.is_dir():
        return {}
    return {d.name: load(d) for d in sorted(root.iterdir()) if d.is_dir()}
