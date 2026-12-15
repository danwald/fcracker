#!/usr/bin/env bash
# Install or update E2B Embed inside the Lima VM at the commit in embed/PIN, apply embed/overrides.env,
# bring the stack up, and write its SDK settings to .e2b/sdk.env on the Mac. Safe to re-run.
#
# Usage: scripts/setup-e2b.sh          (LIMA_VM=<name> for a VM other than "fcracker")
#        scripts/setup-e2b.sh down     stop the stack (keeps its data volumes)

set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
LIMA_VM="${LIMA_VM:-fcracker}"
PIN="$(tr -d '[:space:]' < "$ROOT/embed/PIN")"
# shellcheck disable=SC2016 # $HOME must expand in the guest, not on the Mac
GUEST_DIR='$HOME/e2b'

guest() { limactl shell --workdir / "$LIMA_VM" -- bash -c "$1"; }

if [ "$(limactl list "$LIMA_VM" --format '{{.Status}}' 2>/dev/null)" != "Running" ]; then
  echo "Lima VM '$LIMA_VM' is not running -> make setup-lima" >&2
  exit 1
fi

if [ "${1:-}" = "down" ]; then
  guest "cd $GUEST_DIR && docker compose down"
  exit 0
fi

echo "==> fetching E2B Embed compose files at $PIN"
guest "mkdir -p $GUEST_DIR && cd $GUEST_DIR && curl -fsSL --remote-name-all \
  'https://raw.githubusercontent.com/e2b-dev/runtime/$PIN/embed/compose/{compose.yaml,.env}'"

echo "==> applying embed/overrides.env"
limactl copy "$ROOT/embed/overrides.env" "$LIMA_VM:/tmp/e2b-overrides.env"
# AIDEV-NOTE: drop any key we override from the fetched .env first, so ours is the only definition.
guest "cd $GUEST_DIR && for k in \$(grep -oE '^[A-Z_][A-Z0-9_]*=' /tmp/e2b-overrides.env); do \
  sed -i \"/^\$k/d\" .env; done && cat /tmp/e2b-overrides.env >> .env"

echo "==> docker compose up -d --wait (first run pulls images and builds the base template)"
guest "cd $GUEST_DIR && docker compose up -d --wait"

echo "==> writing .e2b/sdk.env"
mkdir -p "$ROOT/.e2b"
guest "cd $GUEST_DIR && docker compose exec -T ready cat /run/e2b/sdk.env" > "$ROOT/.e2b/sdk.env"
chmod 600 "$ROOT/.e2b/sdk.env"
echo "E2B Embed is up: dashboard http://localhost:3001, SDK settings in .e2b/sdk.env"
