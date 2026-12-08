---
name: openmontage
description: Use the locally installed OpenMontage (agentic video production system) at $HOME/OpenMontage. Covers free/local mode (Piper TTS + Remotion/FFmpeg + free stock/archive footage), install/update script, and how to run it for the user. Use when the user asks to make a video with OpenMontage, install/set up OpenMontage, or says "openmontage", "make a real footage video", "documentary montage", "agentic video pipeline".
---

# OpenMontage (local, free mode)

OpenMontage is installed at `$HOME/OpenMontage` (repo: OpenMontageInc/OpenMontage, AGPL-3.0). It is an agentic video production pipeline (research/script/assets/edit/compose) designed to be driven by an AI coding assistant.

## Free mode (no paid API keys)
- Narration: Piper TTS (installed in OpenMontage venv)
- Composition: Remotion + FFmpeg
- Footage/media: free/open sources (Archive.org, NASA, Wikimedia Commons; Pexels/Unsplash/Pixabay need free dev keys in `.env`)
- Works for image-based explainers and real-footage documentary montage ("use real footage only").

## Install / update
```bash
bash scripts/install_openmontage.sh "$HOME/OpenMontage"
```
This clones/updates, creates `.venv`, installs requirements + `piper-tts`, runs `npm install` in `remotion-composer`, and creates `.env` from `.env.example`.

## Use
```bash
cd "$HOME/OpenMontage"
source .venv/bin/activate
# then run the pipeline/tools as requested; see AGENT_GUIDE.md and PROJECT_CONTEXT.md
```
Config: `$HOME/OpenMontage/.env` (optional paid provider keys like FAL_KEY, ELEVENLABS_API_KEY, etc.). Never commit secrets.

## Notes
- Requires Python 3.10+, FFmpeg, Node.js (already present on this server).
- Heavy GPU/local video models are optional (`make install-gpu`) and not installed by default.
- Outputs/renders stay local; do not push large video files to GitHub.
