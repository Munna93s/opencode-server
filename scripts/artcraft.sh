#!/usr/bin/env bash
# artcraft.sh — install/status/remove the ArtCraft headless CLI tools.
#
#   scripts/artcraft.sh install [tool...]   # default: filmcraft effectcraft photocraft
#   scripts/artcraft.sh status
#   scripts/artcraft.sh uninstall [tool...]
#
# Why these: FilmCraft (video editor), EffectCraft (motion graphics) and
# PhotoCraft (photo editor) are pure-Rust desktop apps, but each ships a
# headless CLI with the full engine — hundreds of commands, an MCP server and
# real H.264 export. That is what this script installs; the GUI binaries are
# skipped (~330 MB saved).
#
# Only the CLI is downloaded from the official GitHub releases, pinned to a
# version known to work here. Binaries are NOT committed to the repo.
set -euo pipefail

ROOT="${ARTCRAFT_DIR:-$HOME/.local/opt/artcraft}"
BIN_DIR="${ARTCRAFT_BIN:-$HOME/.local/bin}"
ALL_TOOLS=(filmcraft effectcraft photocraft)

# Pinned versions verified on 2026-12-07 (linux-x86_64).
declare -A PIN=(
  [filmcraft]="0.21.1"
  [effectcraft]="0.26.0"
  [photocraft]="0.24.2"
)
declare -A REPO=(
  [filmcraft]="storytold/filmcraft"
  [effectcraft]="storytold/effectcraft"
  [photocraft]="storytold/photocraft"
)

die() { echo "ERROR: $*" >&2; exit 1; }

install_tool() {
  local tool="$1" ver="${2:-${PIN[$1]}}" repo="${REPO[$1]}"
  local name="${tool}-cli"
  if [ -x "$BIN_DIR/$name" ] && "$BIN_DIR/$name" --version >/dev/null 2>&1; then
    echo "  $tool: already installed ($("$BIN_DIR/$name" --version 2>&1 | head -1))"
    return 0
  fi
  [ -n "$ver" ] || die "no version for $tool"
  local url="https://github.com/$repo/releases/download/v$ver/$tool-$ver-linux-x86_64.tar.gz"
  local tmp; tmp="$(mktemp -d /tmp/opencode/artcraft-XXXXXX)"
  echo "  $tool: downloading v$ver"
  curl -fL --retry 3 -m 900 -o "$tmp/$tool.tar.gz" "$url" -s \
    || { rm -rf "$tmp"; die "$tool download failed ($url)"; }
  # Extract only the CLI binary: */bin/<tool>-cli
  tar xzf "$tmp/$tool.tar.gz" -C "$tmp" --wildcards '*/bin/*-cli' 2>/dev/null \
    || { rm -rf "$tmp"; die "$tool: archive layout unexpected"; }
  local found; found="$(find "$tmp" -type f -name "$name" -perm -u+x | head -1)"
  [ -n "$found" ] || { rm -rf "$tmp"; die "$tool: $name not found in archive"; }
  mkdir -p "$ROOT/$tool-$ver/bin" "$BIN_DIR"
  install -m 0755 "$found" "$ROOT/$tool-$ver/bin/$name"
  ln -sfn "$ROOT/$tool-$ver/bin/$name" "$BIN_DIR/$name"
  rm -rf "$tmp"
  if "$BIN_DIR/$name" --version >/dev/null 2>&1; then
    echo "  $tool: installed $("$BIN_DIR/$name" --version 2>&1 | head -1) -> $BIN_DIR/$name"
  else
    die "$tool: installed binary does not run (missing system library?)"
  fi
}

cmd_install() {
  local tools=("$@"); [ ${#tools[@]} -gt 0 ] || tools=("${ALL_TOOLS[@]}")
  mkdir -p "$ROOT" "$BIN_DIR"
  echo "Installing ArtCraft headless CLIs into $ROOT (symlinks in $BIN_DIR)"
  local t
  for t in "${tools[@]}"; do
    case "$t" in filmcraft|effectcraft|photocraft) install_tool "$t" ;; *) die "unknown tool: $t" ;; esac
  done
  echo
  echo "Note: these need no display and no API key. Verify with: $0 status"
}

cmd_status() {
  local t name ok=0
  for t in "${ALL_TOOLS[@]}"; do
    name="$t-cli"
    if [ -x "$BIN_DIR/$name" ]; then
      printf '  %-12s %s\n' "$t" "$("$BIN_DIR/$name" --version 2>&1 | head -1)"
      ok=$((ok+1))
    else
      printf '  %-12s not installed\n' "$t"
    fi
  done
  [ "$ok" -eq ${#ALL_TOOLS[@]} ] || echo "  (install with: $0 install)"
}

cmd_uninstall() {
  local tools=("$@"); [ ${#tools[@]} -gt 0 ] || tools=("${ALL_TOOLS[@]}")
  local t name
  for t in "${tools[@]}"; do
    name="$t-cli"
    rm -f "$BIN_DIR/$name"
    rm -rf "$ROOT/$t"-*
    echo "  removed $t"
  done
}

case "${1:-status}" in
  install) shift; cmd_install "$@" ;;
  status|--status) cmd_status ;;
  uninstall|remove) shift; cmd_uninstall "$@" ;;
  *) echo "usage: $0 {install|status|uninstall} [tool...]" >&2; exit 2 ;;
esac
