"""E2B backend: one fresh Firecracker microVM per call, from the environment's template.

Connection settings (E2B_API_KEY, E2B_API_URL, ...) come from the environment; locally
they are written to .e2b/sdk.env by `make setup-e2b`.
"""

from __future__ import annotations

import json
from dataclasses import asdict

import httpx
from e2b import AsyncSandbox, CommandExitException
from e2b.exceptions import (
    FileNotFoundException,
    NotFoundException,
    RateLimitException,
    SandboxException,
    TimeoutException,
)

from fcracker.backends.base import JOB_DIR, RUNNER_PATH, BackendUnavailable, ExecResult, Job
from fcracker.environments import Environment

# Extra sandbox lifetime beyond the call's own limit, so E2B kills the VM itself if this
# process dies mid-call. The command timeout below is what enforces timeout_s.
SANDBOX_GRACE_S = 30


class E2BBackend:
    async def run(self, env: Environment, job: Job, timeout_s: int) -> ExecResult:
        try:
            # AIDEV-NOTE: sole egress control; guarded by e2e test_no_network.
            sbx = await AsyncSandbox.create(
                env.template,
                timeout=timeout_s + SANDBOX_GRACE_S,
                allow_internet_access=False,
                metadata={"environment": env.name},
            )
        except (RateLimitException, SandboxException, httpx.HTTPError) as exc:
            raise BackendUnavailable(
                f"could not start a sandbox for {env.template}: {exc}"
            ) from exc

        try:
            await sbx.files.write(f"{JOB_DIR}/request.json", json.dumps(asdict(job)))
            try:
                cmd = await sbx.commands.run(
                    f"python {RUNNER_PATH} {JOB_DIR}", timeout=timeout_s
                )
                stdout, stderr = cmd.stdout, cmd.stderr
            except CommandExitException as exc:
                # The runner itself died (e.g. killed for memory); result.json may be missing.
                stdout, stderr = exc.stdout, exc.stderr
            except TimeoutException:
                return ExecResult(outcome=None, timed_out=True)

            try:
                raw = await sbx.files.read(f"{JOB_DIR}/result.json")
            except (FileNotFoundException, NotFoundException):
                return ExecResult(outcome=None, stdout=stdout, stderr=stderr)
            return ExecResult(outcome=json.loads(raw), stdout=stdout, stderr=stderr)
        finally:
            await sbx.kill()
