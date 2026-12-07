#!/usr/bin/env bash
# repo-check.sh — fast first-pass review of a GitHub repo before installing it.
#
#   scripts/repo-check.sh <url | owner/repo> [more...]
#
# Prints the facts that decide "is this useful here?": licence, activity, size,
# language, Linux release assets, and whether the README mentions a headless
# CLI / MCP server / Docker / API key. It writes nothing to the repo; READMEs
# are cached under /tmp/opencode/repo-reviews/<owner>-<repo>/.
#
# This does NOT install anything. It is the cheap step before a decision.
set -uo pipefail

CACHE="${REPO_REVIEW_DIR:-/tmp/opencode/repo-reviews}"
mkdir -p "$CACHE"

slug() { sed -E 's#^https?://(www\.)?github\.com/##; s#\.git$##; s#/+$##' <<<"$1" | cut -d/ -f1-2; }

check_one() {
  local input="$1" repo owner name dir meta
  repo="$(slug "$input")"
  if ! [[ "$repo" =~ ^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$ ]]; then
    echo "!! not a GitHub repo: $input" >&2; return 1
  fi
  owner="${repo%%/*}"; name="${repo##*/}"; dir="$CACHE/${owner}-${name}"
  mkdir -p "$dir"

  meta="$(curl -sL -m 25 "https://api.github.com/repos/$repo")"
  if ! grep -q '"full_name"' <<<"$meta"; then
    echo "!! API returned no repo for $repo (typo, private, or rate limit)" >&2
    printf '%s\n' "$meta" | head -5 >&2
    return 1
  fi
  printf '%s' "$meta" > "$dir/meta.json"

  local branch; branch="$(python3 -c "import json,sys;print(json.load(open('$dir/meta.json')).get('default_branch','main'))")"
  curl -sL -m 30 "https://raw.githubusercontent.com/$repo/$branch/README.md" -o "$dir/README.md"
  [ -s "$dir/README.md" ] || curl -sL -m 30 "https://raw.githubusercontent.com/$repo/$branch/readme.md" -o "$dir/README.md"

  curl -sL -m 25 "https://api.github.com/repos/$repo/releases/latest" -o "$dir/release.json"

  python3 - "$dir" "$repo" <<'PY'
import json, os, re, sys
d, repo = sys.argv[1], sys.argv[2]
m = json.load(open(os.path.join(d, "meta.json")))
try: rel = json.load(open(os.path.join(d, "release.json")))
except Exception: rel = {}
readme = ""
p = os.path.join(d, "README.md")
if os.path.exists(p):
    readme = open(p, encoding="utf-8", errors="ignore").read()
low = readme.lower()

def has(*words): return [w for w in words if w in low]

lic = (m.get("license") or {}).get("spdx_id") or "none"
print(f"\n=== {m.get('full_name')} ===")
print(f"desc     : {(m.get('description') or '').strip()[:160]}")
print(f"licence  : {lic}   lang: {m.get('language')}   size: {round((m.get('size') or 0)/1024,1)} GB(ish repo units)")
print(f"activity : created {str(m.get('created_at'))[:10]}  pushed {str(m.get('pushed_at'))[:10]}  archived={m.get('archived')}")
print(f"social   : {m.get('stargazers_count')} stars, {m.get('forks_count')} forks, {m.get('open_issues_count')} open issues")
print(f"homepage : {m.get('homepage') or '-'}")

assets = [a for a in (rel.get('assets') or []) if 'linux' in a['name'].lower()]
print(f"release  : {rel.get('tag_name') or 'none'} ({str(rel.get('published_at'))[:10]})  linux assets: {len(assets)}")
for a in assets[:6]:
    print(f"           - {a['name']}  {round(a['size']/1048576,1)} MB")

signals = {
    "headless/CLI": has("cli", "command line", "headless", "command-line"),
    "MCP server": has("mcp"),
    "Docker": has("docker", "docker-compose"),
    "API key needed": has("api key", "api_key", "token", "sign in", "login"),
    "GPU/CUDA": has("cuda", "gpu", "nvidia"),
    "pip/npm install": has("pip install", "npm install", "pipx", "cargo install"),
    "GUI only": ["yes"] if (has("desktop app", "gui") and not has("cli", "headless")) else [],
}
print("signals  : " + ", ".join(f"{k}={len(v)}" if v else k+"=0" for k, v in signals.items()))
print(f"readme   : {len(readme.splitlines())} lines -> {p}")
PY
}

for arg in "$@"; do check_one "$arg"; done
[ $# -gt 0 ] || { echo "usage: $0 <github-url|owner/repo> [more...]" >&2; exit 2; }
