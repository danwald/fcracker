"""Smoke test: boot one Firecracker sandbox in E2B Embed, run a command, kill it.

Run with `make e2b-smoke`, which loads .e2b/sdk.env and pins the SDK version.
"""

import sys
import time

from e2b import Sandbox

EXPECTED = "hello from the sandbox"

start = time.perf_counter()
sbx = Sandbox.create("base")
created = time.perf_counter() - start
try:
    result = sbx.commands.run(f"echo {EXPECTED}")
    kernel = sbx.commands.run("uname -r").stdout.strip()
finally:
    sbx.kill()

out = result.stdout.strip()
print(out)
print(
    f"sandbox {sbx.sandbox_id}: created in {created * 1000:.0f} ms, guest kernel {kernel}"
)
sys.exit(0 if out == EXPECTED else 1)
