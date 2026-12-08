---
name: lemo-opuscar
description: Use the locally installed Lemo-Opuscar style library at $HOME/lemo-opuscar. 99 code-rendered film styles (canvas/WebGL + ffmpeg + TTS/music) for coding agents. Use when the user asks to make a film/video in a Lemo-Opuscar style, browse styles, install/update Lemo-Opuscar, or says "lemo-opuscar", "opuscar", "code-rendered film style".
---

# Lemo-Opuscar (local)

Lemo-Opuscar is installed at `$HOME/lemo-opuscar` (repo: lemomo-ai/lemo-opuscar). It provides 99 film styles; each style has a `STYLE.md` and demo. Films are made by code (Playwright-rendered canvas/WebGL frames + ffmpeg + optional TTS/music), not AI video-generation models.

## Install / update
```bash
bash scripts/install_lemo_opuscar.sh "$HOME/lemo-opuscar"
```
Installs/updates the sparse library and core deps (Node packages, Playwright Chromium headless shell, Python venv + core requirements). Optional tiers:
```bash
cd "$HOME/lemo-opuscar" && sh plugin/skills/lemo-opuscar/scripts/setup.sh deps voice music
```

## Use
- Style index: `$HOME/lemo-opuscar/styles/README.md` (99 styles)
- Per-style guide: `$HOME/lemo-opuscar/styles/<style>/STYLE.md`
- Core guides: `$HOME/lemo-opuscar/DIRECTOR.md`, `$HOME/lemo-opuscar/TECHNIQUE.md`
- Make a film by following the chosen `STYLE.md` + DIRECTOR/TECHNIQUE, rendering with `core/render` tools and ffmpeg. Default 1920x1080@24fps.
- 3 styles (Manga Panels, Text Flash Cuts, Comic History Cartoon) need an external image generator; others do not.

## Notes
- Requires Node 20+, ffmpeg 7+, Python 3.11+ (present on this server).
- Best tuned for Claude Fable/Opus/Sonnet; results may vary on other models.
- Keep renders local; do not push large video files to GitHub.
