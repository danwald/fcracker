# fcracker

## Prerequisites

```bash
make check-prereqs
```

Read-only check of the host (Apple Silicon M3+, macOS 15+, RAM, disk, Docker, `uv`, `limactl`) and, if the
Lima VM is running, the guest (`vmType: vz`, nested virtualization, `/dev/kvm`, 4 KiB pages, `aarch64`, VM
size, Docker + Compose). Exits non-zero if any check fails. Set `LIMA_VM=<name>` to check a VM other than
`fcracker`.

## Lima VM

```bash
make setup-lima     # create (if missing) / start (if stopped) the VM, then run check-prereqs
make destroy-lima   # stop and delete the VM and its disk (asks first)
```

The VM is defined in `lima/fcracker.yaml`: Ubuntu LTS, `vmType: vz`, nested virtualization (`/dev/kvm`),
rootful Docker, 6 CPUs / 8 GiB / 60 GiB. It has no host mounts and cannot reach the Mac's loopback services,
because it will host untrusted code. Override sizing at creation with `LIMA_CPUS`, `LIMA_MEMORY` and
`LIMA_DISK` (GiB).
