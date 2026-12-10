# Film Maker Tools — Install Status (Dastan)

Saved: 2026-12-10 (server local install)

## 1) OpenMontage (real-footage/documentary pipeline) ✅ installed
- Repo: https://github.com/OpenMontageInc/OpenMontage
- Local path: `$HOME/OpenMontage` (`/home/runner/OpenMontage`)
- Type: agentic video production pipeline (research/script/assets/edit/compose)
- Free/local mode: Piper TTS + Remotion + FFmpeg + free/open footage sources
- Status:
  - venv: OK (`$HOME/OpenMontage/.venv`)
  - remotion deps: OK (`remotion-composer/node_modules`)
  - `.env` created from `.env.example` (no paid keys required for free mode)
- Activate/use:
  ```bash
  cd "$HOME/OpenMontage"
  source .venv/bin/activate
  # then follow AGENT_GUIDE.md / PROJECT_CONTEXT.md
  ```
- Reinstall/update (permanent script): `scripts/install_openmontage.sh "$HOME/OpenMontage"`

## 2) Lemo-Opuscar (code-rendered film styles) ✅ installed
- Repo: https://github.com/lemomo-ai/lemo-opuscar
- Local path: `$HOME/lemo-opuscar` (`/home/runner/lemo-opuscar`)
- Type: 99 code-rendered film styles (canvas/WebGL + ffmpeg + optional TTS/music)
- Status:
  - core: OK
  - styles: OK (styles library installed)
  - node deps: OK
  - python venv: OK
  - core deps installed (Playwright Chromium headless shell + ffmpeg helper)
  - optional packages not installed: `voice`, `music` (install only when needed)
- Use:
  - Styles index: `$HOME/lemo-opuscar/styles/README.md`
  - Style guide: `$HOME/lemo-opuscar/styles/<style>/STYLE.md`
  - Core guides: `$HOME/lemo-opuscar/DIRECTOR.md`, `$HOME/lemo-opuscar/TECHNIQUE.md`
- Reinstall/update (permanent script): `scripts/install_lemo_opuscar.sh "$HOME/lemo-opuscar"`

## Dastan ke liye kaunsa use karein
- **OpenMontage** = real-footage documentary/reel pipeline (Dastan ke liye zyada fit).
- **Lemo-Opuscar** = stylized/code-rendered visual films (alag style look ke liye).

## Notes
- Dono tools local installed hain; heavy binaries/node_modules/venv/media repo me push nahi kiye.
- Repo me sirf ye text setup memory + install scripts safe hain.
- Dastan format rules: `docs/dastan-ep1-memory.md` follow karo (9:16, Hinglish VO, 30-sec sample pehle).
