# Tasks

## 1. Host checks

- [ ] 1.1 Create `scripts/check-prereqs.sh` with PASS/WARN/FAIL reporting, fix hints and a summary line; verify `bash -n` and `shellcheck` (if installed) report no errors
- [ ] 1.2 Add host checks (M3+ Apple Silicon, macOS >= 15, RAM, free disk, Docker CLI + daemon, `uv`, `limactl`); verify by running the script on this Mac and comparing each line with `sysctl`, `sw_vers`, `df` and `docker info` output
- [ ] 1.3 Exit non-zero when any check FAILs and zero otherwise (WARNs do not fail); verify with `echo $?` after a run

## 2. Guest checks

- [ ] 2.1 Skip guest checks with a WARN and a `limactl` hint when Lima is missing or the VM does not exist or is not running; verify on this Mac (Lima not installed)
- [ ] 2.2 Add guest checks via `limactl shell` (`vmType=vz` + nested virtualization, `/dev/kvm` rw, PAGESIZE 4096, `aarch64`, VM memory/CPU, Docker + Compose); verify each check's command manually with `bash -n` and against a running VM once one exists
- [ ] 2.3 Allow overriding the VM name via `LIMA_VM` (default `fcracker`); verify `LIMA_VM=nope scripts/check-prereqs.sh` reports the VM as missing

## 3. Entry point and docs

- [ ] 3.1 Add a `Makefile` with a `check-prereqs` target; verify `make check-prereqs` runs the script and propagates its exit code
- [ ] 3.2 Document `make check-prereqs` and what it checks in `README.md`; verify the documented command runs as written
