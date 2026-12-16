"""Build each environment under environments/ into an E2B template named fcracker-<name>.

Usage: uv run python scripts/build_envs.py [NAME ...]     (default: every environment)

Each template is a Python image with exactly the packages in the environment's uv.lock
(installed hash-checked with uv, which is removed afterwards) and the runner baked in. A stale
lock stops the build. E2B caches layers, so rebuilding an unchanged environment is quick.
"""

from __future__ import annotations

import argparse
import base64
import re
import subprocess
import sys
import time
from importlib.resources import files

from e2b import Template
from e2b.template.logger import LogEntry
from e2b.template.main import TemplateBuilder

from fcracker import environments
from fcracker.backends.base import RUNNER_PATH
from fcracker.environments import PYTHON_VERSION, Environment

# AIDEV-NOTE: runner is package data (fcracker/runner.py): found from source and wheel installs.
RUNNER = files("fcracker").joinpath("runner.py")
# AIDEV-NOTE: sized for the one-sandbox hugepage pool (HUGEPAGES=384, one 512 MiB sandbox).
CPU_COUNT = 1
MEMORY_MB = 512


def _uv(*args: str) -> str:
    proc = subprocess.run(["uv", *args], capture_output=True, text=True)
    if proc.returncode != 0:
        raise SystemExit(f"uv {' '.join(args)} failed:\n{proc.stderr}")
    return proc.stdout


def locked_requirements(env: Environment) -> str:
    """The environment's full locked set as hashed requirements; fails if the lock is stale."""
    project = str(env.directory)
    try:
        _uv("lock", "--check", "--project", project)
    except SystemExit as exc:
        raise SystemExit(
            f"{env.name}: uv.lock is stale; run `make lock-envs ENV={env.name}`\n{exc}"
        ) from None
    return _uv(
        "export",
        "--frozen",
        "--project",
        project,
        "--format",
        "requirements-txt",
        "--no-header",
        "--no-emit-project",
    )


def host_uv_version() -> str:
    match = re.search(r"\d+\.\d+\.\d+", _uv("--version"))
    if not match:
        raise SystemExit("could not read the uv version")
    return match.group(0)


def install_locked_cmd(requirements: str, uv_version: str) -> str:
    # AIDEV-NOTE: --require-hashes + --no-deps installs exactly the lock; uv is removed so the
    # sandbox keeps no extra installer. Files go base64-encoded since copy() needs port 5008.
    encoded = base64.b64encode(requirements.encode()).decode()
    # /tmp is a ~240 MB tmpfs in E2B sandboxes; large wheels (scipy) must unpack on disk.
    work = "/var/tmp/fcracker-install"
    reqs = f"{work}/requirements.txt"
    return (
        f"mkdir -p {work} && export TMPDIR={work} "
        f"&& python -m pip install --no-cache-dir uv=={uv_version} "
        f"&& echo {encoded} | base64 -d > {reqs} "
        f"&& uv pip install --system --no-cache --require-hashes --no-deps -r {reqs} "
        f"&& python -m pip uninstall -y uv && rm -rf {work}"
    )


def install_runner_cmd() -> str:
    # copy() uploads through E2B's port 5008, deliberately not forwarded to the Mac,
    # so the runner travels inside the build step itself.
    encoded = base64.b64encode(RUNNER.read_bytes()).decode()
    directory = RUNNER_PATH.rsplit("/", 1)[0]
    return (
        f"mkdir -p {directory} && echo {encoded} | base64 -d > {RUNNER_PATH} "
        f"&& chmod 0644 {RUNNER_PATH}"
    )


def template_for(env: Environment, requirements: str, uv_version: str) -> TemplateBuilder:
    tpl = Template().from_python_image(PYTHON_VERSION)
    if requirements.strip():
        tpl = tpl.run_cmd(install_locked_cmd(requirements, uv_version), user="root")
    return tpl.run_cmd(install_runner_cmd(), user="root")


def build(env: Environment, uv_version: str) -> None:
    requirements = locked_requirements(env)
    locked = ", ".join(f"{k}=={v}" for k, v in env.packages.items()) or "stdlib only"
    print(f"==> building {env.template} ({locked})")
    start = time.perf_counter()
    Template.build(
        template_for(env, requirements, uv_version),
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
    uv_version = host_uv_version()
    for name in args.names or list(envs):
        build(envs[name], uv_version)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
