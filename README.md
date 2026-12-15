# fcracker

## Prerequisites

```bash
make check-prereqs
```

Read-only check of the host (Apple Silicon M3+, macOS 15+, RAM, disk, Docker, `uv`, `limactl`) and, if the
Lima VM is running, the guest (`vmType: vz`, nested virtualization, `/dev/kvm`, 4 KiB pages, `aarch64`, VM
size, Docker + Compose). Exits non-zero if any check fails. Set `LIMA_VM=<name>` to check a VM other than
`fcracker`.
