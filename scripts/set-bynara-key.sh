#!/usr/bin/env bash
# Store a byNara API key outside the repository, without echoing it.
# Usage: bash scripts/set-bynara-key.sh
set -euo pipefail

ENV_FILE="${HOME}/.config/opencode/.env.local"
umask 077
mkdir -p "$(dirname "$ENV_FILE")"
touch "$ENV_FILE"

tmp="$(mktemp "${ENV_FILE}.XXXXXX")"
# Keep any other keys already in the file; drop an old BYNARA_API_KEY line.
grep -v '^BYNARA_API_KEY=' "$ENV_FILE" >"$tmp" || true

printf 'byNara API key (input hidden): ' >&2
IFS= read -rs KEY
printf '\n' >&2

if [ -z "$KEY" ]; then
  rm -f "$tmp"
  echo "Empty key - nothing saved." >&2
  exit 1
fi

printf 'BYNARA_API_KEY=%s\n' "$KEY" >>"$tmp"
mv -f "$tmp" "$ENV_FILE"
chmod 600 "$ENV_FILE"

echo "Saved to $ENV_FILE (mode 600)."
echo "Load it into the running OpenCode service with: opencode service restart"
