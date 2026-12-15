"""Build each environment under environments/ into an E2B template named fcracker-<name>.

Usage: uv run python scripts/build_envs.py [NAME ...]     (default: every environment)

Each template is a Python image with the environment's pinned libraries and the runner baked in.
E2B caches layers, so rebuilding an unchanged environment is quick.
"""

from __future__ import annotations

import argparse
import base64
import sys
import time
from importlib.resources import files

from e2b import Template
from e2b.template.logger import LogEntry
from e2b.template.main import TemplateBuilder

from fcracker import environments
from fcracker.backends.base import RUNNER_PATH
from fcracker.environments import Environment

PYTHON_VERSION = "3.12"
# AIDEV-NOTE: runner is package data (fcracker/runner.py): found from source and wheel installs.
RUNNER = files("fcracker").joinpath("runner.py")
# AIDEV-NOTE: sized for the one-sandbox hugepage pool (HUGEPAGES=384, one 512 MiB sandbox).
CPU_COUNT = 1
MEMORY_MB = 512


def install_runner_cmd() -> str:
    # copy() uploads through E2B's port 5008, deliberately not forwarded to the Mac,
    # so the runner travels inside the build step itself.
    encoded = base64.b64encode(RUNNER.read_bytes()).decode()
    directory = RUNNER_PATH.rsplit("/", 1)[0]
    return (
        f"mkdir -p {directory} && echo {encoded} | base64 -d > {RUNNER_PATH} "
        f"&& chmod 0644 {RUNNER_PATH}"
    )


def template_for(env: Environment) -> TemplateBuilder:
    tpl = Template().from_python_image(PYTHON_VERSION)
    if env.pins:
        tpl = tpl.pip_install(env.pins)
    return tpl.run_cmd(install_runner_cmd(), user="root")


def build(env: Environment) -> None:
    print(f"==> building {env.template} ({', '.join(env.pins) or 'stdlib only'})")
    start = time.perf_counter()
    Template.build(
        template_for(env),
        env.template,
        cpu_count=CPU_COUNT,
        memory_mb=MEMORY_MB,
        on_build_logs=_log,
    )
    print(f"==> {env.template} ready in {time.perf_counter() - start:.0f}s")


def _log(entry: LogEntry) -> None:
    print(f"    [{entry.level}] {entry.message}")


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("names", nargs="*", help="environments to build (default: all)")
    args = parser.parse_args(argv)

    envs = environments.discover()
    unknown = [n for n in args.names if n not in envs]
    if unknown:
        print(f"unknown environment(s): {', '.join(unknown)}; have {', '.join(envs)}")
        return 2
    for name in args.names or list(envs):
        build(envs[name])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
