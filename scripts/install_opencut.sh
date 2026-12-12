#!/usr/bin/env bash
# OpenCut editors: classic (working) + rewrite (in development). Extracted from
# setup.sh's old [1/8]-[8/8] section so the CPU editors come back on every boot.
#
#   bash scripts/install_opencut.sh
#
# proto installs the tool versions pinned in OpenCut/.prototools (moon, bun, rust).
# bun is installed globally here (the old [4/8] npm step used to provide it).
# Both clones are git-ignored and recreated by this script. Safe to re-run.
# Classic needs local Postgres + Redis via docker compose; if Docker is missing
# that step warns and only the rewrite is usable.
set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OPENCUT_DIR="$SCRIPT_DIR/OpenCut"
CLASSIC_DIR="$SCRIPT_DIR/OpenCut-classic"

echo "==> OpenCut editors: classic (working) + rewrite (in development)"
if ! command -v proto >/dev/null 2>&1; then
  bash <(curl -fsSL https://moonrepo.dev/install/proto.sh) \
    || echo "WARNING: proto install failed" >&2
fi
export PATH="$HOME/.proto/bin:$PATH"

if ! command -v bun >/dev/null 2>&1; then
  echo "==> bun: installing globally"
  npm install -g bun >/dev/null 2>&1 || echo "WARNING: bun install failed" >&2
fi

if [ ! -d "$OPENCUT_DIR/.git" ]; then
  git clone --depth 1 https://github.com/OpenCut-app/OpenCut.git "$OPENCUT_DIR" \
    || echo "WARNING: OpenCut rewrite clone failed" >&2
fi
if [ ! -d "$CLASSIC_DIR/.git" ]; then
  git clone --depth 1 https://github.com/OpenCut-app/opencut-classic.git "$CLASSIC_DIR" \
    || echo "WARNING: OpenCut classic clone failed" >&2
fi

# The rewrite has no root package.json; each app under apps/ installs its own deps.
if [ -d "$OPENCUT_DIR" ]; then
  (
    cd "$OPENCUT_DIR"
    export PATH="$HOME/.proto/bin:$PATH"
    proto use || echo "WARNING: proto use failed" >&2
    bun install --cwd apps/web || echo "WARNING: OpenCut web deps failed" >&2
    bun install --cwd apps/api || echo "WARNING: OpenCut api deps failed" >&2
  ) || true
fi
# Classic needs local Postgres + Redis and a Next.js dev server.
if [ -d "$CLASSIC_DIR" ]; then
  (
    cd "$CLASSIC_DIR"
    [ -f apps/web/.env.local ] || cp apps/web/.env.example apps/web/.env.local
    bun install || echo "WARNING: OpenCut classic deps failed" >&2
    docker compose up -d db redis serverless-redis-http \
      || echo "WARNING: OpenCut classic services failed (Docker missing? rewrite still works)" >&2
  ) || true
fi

echo "==> OpenCut ready. Start: classic: cd OpenCut-classic && bun dev:web (http://localhost:3000);"
echo "    rewrite: cd OpenCut/apps/web && bun run dev (http://localhost:5173); API: cd OpenCut/apps/api && bun run dev (http://localhost:8787)"
