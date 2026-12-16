#!/usr/bin/env bash
# Read-only prerequisite checks for the Phase 0 spike:
#   Mac (M3+, macOS 15+) -> Lima VM (vz + nested virt, /dev/kvm) -> E2B Embed -> Firecracker
# Never installs, creates, starts or reconfigures anything. Exit 1 if any check FAILs.
#
# Usage: scripts/check-prereqs.sh        (LIMA_VM=<name> to check a VM other than "fcracker")

set -u

LIMA_VM="${LIMA_VM:-fcracker}"
LIMA_HOME="${LIMA_HOME:-$HOME/.lima}"

# AIDEV-NOTE: thresholds are provisional guesses; revisit once the spike measures E2B Embed's real usage.
HOST_RAM_MIN_GB=16
HOST_RAM_REC_GB=32
HOST_DISK_MIN_GB=20
HOST_DISK_REC_GB=40
VM_RAM_REC_GB=8
VM_CPUS_REC=4

FAILS=0
WARNS=0

if [ -t 1 ]; then
  C_PASS=$'\033[32m' C_WARN=$'\033[33m' C_FAIL=$'\033[31m' C_SKIP=$'\033[2m' C_OFF=$'\033[0m'
else
  C_PASS='' C_WARN='' C_FAIL='' C_SKIP='' C_OFF=''
fi

pass() { printf '  %sPASS%s  %s\n' "$C_PASS" "$C_OFF" "$1"; }
warn() { printf '  %sWARN%s  %s\n' "$C_WARN" "$C_OFF" "$1"; [ -n "${2:-}" ] && printf '        -> %s\n' "$2"; WARNS=$((WARNS + 1)); }
fail() { printf '  %sFAIL%s  %s\n' "$C_FAIL" "$C_OFF" "$1"; [ -n "${2:-}" ] && printf '        -> %s\n' "$2"; FAILS=$((FAILS + 1)); }
skip() { printf '  %sSKIP%s  %s\n' "$C_SKIP" "$C_OFF" "$1"; }

have() { command -v "$1" >/dev/null 2>&1; }

# ---------------------------------------------------------------- host

check_chip() {
  local arch brand gen
  arch="$(uname -m)"
  brand="$(sysctl -n machdep.cpu.brand_string 2>/dev/null || echo unknown)"
  if [ "$arch" != "arm64" ]; then
    fail "Apple Silicon required (found $arch, $brand)" "nested virtualization needs an M3 or later Mac"
    return
  fi
  gen="$(printf '%s' "$brand" | sed -nE 's/.*Apple M([0-9]+).*/\1/p')"
  if [ -z "$gen" ]; then
    warn "could not parse chip generation from '$brand'" "nested virtualization needs M3 or later"
  elif [ "$gen" -ge 3 ]; then
    pass "$brand (M3 or later)"
  else
    fail "$brand is older than M3" "nested virtualization needs M3 or later; use a Linux/EC2 host instead"
  fi
}

check_macos() {
  local ver major
  ver="$(sw_vers -productVersion 2>/dev/null || echo 0)"
  major="${ver%%.*}"
  if [ "$major" -ge 15 ]; then
    pass "macOS $ver (>= 15)"
  else
    fail "macOS $ver is older than 15" "upgrade macOS; nested virtualization needs 15+"
  fi
}

check_ram() {
  local gb
  gb=$(( $(sysctl -n hw.memsize) / 1073741824 ))
  if [ "$gb" -lt "$HOST_RAM_MIN_GB" ]; then
    fail "RAM ${gb} GB (< ${HOST_RAM_MIN_GB} GB)" "not enough for Lima + E2B Embed + microVMs"
  elif [ "$gb" -lt "$HOST_RAM_REC_GB" ]; then
    warn "RAM ${gb} GB (${HOST_RAM_REC_GB} GB recommended)" "tight for Lima + E2B Embed; close other apps during the spike"
  else
    pass "RAM ${gb} GB"
  fi
}

check_disk() {
  local gb
  gb=$(( $(df -k / | awk 'NR==2 {print $4}') / 1048576 ))
  if [ "$gb" -lt "$HOST_DISK_MIN_GB" ]; then
    fail "free disk ${gb} GB (< ${HOST_DISK_MIN_GB} GB)" "free up space for the VM disk and images"
  elif [ "$gb" -lt "$HOST_DISK_REC_GB" ]; then
    warn "free disk ${gb} GB (${HOST_DISK_REC_GB} GB recommended)"
  else
    pass "free disk ${gb} GB"
  fi
}

# Host Docker is optional: E2B Embed runs on the Docker inside the Lima VM (checked under [guest]).
check_docker() {
  if ! have docker; then
    warn "docker CLI not found on the Mac (optional; nothing here needs host Docker)"
  elif ! docker info >/dev/null 2>&1; then
    warn "docker CLI found but daemon not reachable (optional; nothing here needs host Docker)"
  else
    pass "docker $(docker version --format '{{.Server.Version}}' 2>/dev/null) (daemon reachable)"
  fi
}

check_tool() {
  local name="$1" hint="$2"
  if have "$name"; then
    pass "$name $("$name" --version 2>/dev/null | grep -oE '[0-9]+\.[0-9]+(\.[0-9]+)?' | head -1)"
  else
    fail "$name not found" "$hint"
  fi
}

# ---------------------------------------------------------------- guest

vm_field() { limactl list "$LIMA_VM" --format "$1" 2>/dev/null; }
in_vm() { limactl shell "$LIMA_VM" -- "$@" 2>/dev/null; }

check_guest() {
  local status vmtype cpus mem_gb conf pagesize arch kernel

  if ! have limactl; then
    warn "guest checks skipped: limactl not installed" "brew install lima"
    return
  fi
  status="$(vm_field '{{.Status}}')"
  if [ -z "$status" ]; then
    warn "guest checks skipped: Lima VM '$LIMA_VM' does not exist" "create it with vmType: vz and nestedVirtualization: true"
    return
  fi
  if [ "$status" != "Running" ]; then
    warn "guest checks skipped: Lima VM '$LIMA_VM' is $status" "limactl start $LIMA_VM"
    return
  fi
  pass "Lima VM '$LIMA_VM' is running"

  vmtype="$(vm_field '{{.VMType}}')"
  if [ "$vmtype" = "vz" ]; then pass "vmType vz"; else fail "vmType is '$vmtype'" "recreate the VM with vmType: vz"; fi

  # AIDEV-NOTE: reads lima.yaml directly; /dev/kvm below is the real proof nested virt works.
  conf="$LIMA_HOME/$LIMA_VM/lima.yaml"
  if grep -Eq '^[[:space:]]*nestedVirtualization:[[:space:]]*true' "$conf" 2>/dev/null; then
    pass "nestedVirtualization: true in $conf"
  else
    fail "nestedVirtualization not enabled in $conf" "set nestedVirtualization: true and restart the VM"
  fi

  if in_vm test -c /dev/kvm; then
    if in_vm sh -c 'test -r /dev/kvm && test -w /dev/kvm'; then
      pass "/dev/kvm present and read/writable"
    else
      fail "/dev/kvm present but not read/writable by the VM user" "add the user to the kvm group inside the VM"
    fi
  else
    fail "/dev/kvm missing in guest" "nested virtualization is not active"
  fi

  pagesize="$(in_vm getconf PAGESIZE)"
  if [ "$pagesize" = "4096" ]; then
    pass "guest PAGESIZE 4096"
  else
    fail "guest PAGESIZE is '${pagesize:-unknown}'" "E2B needs a 4 KiB page kernel; use a 4K-page guest image"
  fi

  arch="$(in_vm uname -m)"
  if [ "$arch" = "aarch64" ]; then pass "guest arch aarch64"; else fail "guest arch is '${arch:-unknown}'"; fi

  # E2B restores sandboxes with userfaultfd write-protect, which arm64 gained in Linux 6.10.
  kernel="$(in_vm uname -r)"
  if printf '%s\n%s\n' "6.10" "${kernel%%-*}" | sort -V -C; then
    pass "guest kernel $kernel (>= 6.10)"
  else
    fail "guest kernel '${kernel:-unknown}' is older than 6.10" "use a newer Ubuntu image or install linux-generic-hwe"
  fi

  if in_vm test -c /dev/net/tun; then
    pass "/dev/net/tun present"
  else
    fail "/dev/net/tun missing in guest" "load the tun module (modprobe tun)"
  fi

  cpus="$(vm_field '{{.CPUs}}')"
  mem_gb=$(( $(vm_field '{{.Memory}}' || echo 0) / 1073741824 ))
  if [ "${cpus:-0}" -ge "$VM_CPUS_REC" ] && [ "$mem_gb" -ge "$VM_RAM_REC_GB" ]; then
    pass "VM sized ${cpus} CPUs / ${mem_gb} GB"
  else
    warn "VM sized ${cpus:-?} CPUs / ${mem_gb} GB (${VM_CPUS_REC} CPUs / ${VM_RAM_REC_GB} GB recommended)" "limactl edit $LIMA_VM --cpus N --memory N"
  fi

  if ! in_vm docker info >/dev/null; then
    fail "docker not usable inside the VM" "install Docker in the guest and add the user to the docker group"
  elif ! in_vm docker compose version >/dev/null; then
    fail "docker compose plugin missing inside the VM" "install docker-compose-plugin in the guest"
  else
    pass "docker + compose usable inside the VM"
  fi
}

# ---------------------------------------------------------------- main

echo "[host]"
check_chip
check_macos
check_ram
check_disk
check_docker
check_tool uv "curl -LsSf https://astral.sh/uv/install.sh | sh"
check_tool limactl "brew install lima"

echo "[guest: $LIMA_VM]"
check_guest

echo "---"
echo "$FAILS FAIL, $WARNS WARN"
[ "$FAILS" -eq 0 ]
