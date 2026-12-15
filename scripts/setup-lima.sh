#!/usr/bin/env bash
# Create (if missing) and start (if stopped) the Lima VM defined in lima/fcracker.yaml,
# then run the prerequisite checks. Safe to re-run.
#
# Usage: scripts/setup-lima.sh
#   LIMA_VM=<name>                VM name (default: fcracker)
#   LIMA_CPUS / LIMA_MEMORY (GiB) / LIMA_DISK (GiB)   override the yaml sizing at creation time

set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
LIMA_VM="${LIMA_VM:-fcracker}"
CONFIG="$ROOT/lima/fcracker.yaml"

if ! command -v limactl >/dev/null 2>&1; then
  echo "limactl not found -> brew install lima" >&2
  exit 1
fi

status="$(limactl list "$LIMA_VM" --format '{{.Status}}' 2>/dev/null || true)"

if [ -z "$status" ]; then
  create_args=(--name "$LIMA_VM" --tty=false)
  [ -n "${LIMA_CPUS:-}" ] && create_args+=(--cpus "$LIMA_CPUS")
  [ -n "${LIMA_MEMORY:-}" ] && create_args+=(--memory "$LIMA_MEMORY")
  [ -n "${LIMA_DISK:-}" ] && create_args+=(--disk "$LIMA_DISK")
  echo "==> creating Lima VM '$LIMA_VM' from $CONFIG"
  limactl create "${create_args[@]}" "$CONFIG"
  status="Stopped"
fi

# portForwards can change after creation (other settings need a re-create): copy them from the
# repo config into the instance when they differ. Applying them needs a stop/start.
want="$(limactl yq -o=json -I=0 '.portForwards // []' "$CONFIG")"
have="$(limactl yq -o=json -I=0 '.portForwards // []' "${LIMA_HOME:-$HOME/.lima}/$LIMA_VM/lima.yaml")"
if [ "$want" != "$have" ]; then
  echo "==> updating portForwards of '$LIMA_VM' (restarts the VM)"
  [ "$status" = "Running" ] && limactl stop "$LIMA_VM"
  limactl edit --tty=false --set ".portForwards = $want" "$LIMA_VM"
  status="Stopped"
fi

if [ "$status" != "Running" ]; then
  echo "==> starting Lima VM '$LIMA_VM'"
  limactl start --tty=false "$LIMA_VM"
else
  echo "==> Lima VM '$LIMA_VM' already running"
fi

echo "==> checking prerequisites"
LIMA_VM="$LIMA_VM" "$ROOT/scripts/check-prereqs.sh"
