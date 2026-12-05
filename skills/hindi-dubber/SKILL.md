---
name: hindi-dubber
description: Free local Hindi dubbing app in app/. Upload a video (or paste a YouTube/Instagram link) in any language and it detects the spoken language, transcribes, translates to Hindi, gives every character their own Hindi voice, keeps the background music and renders a Hindi-dubbed MP4. Use when the user asks to dub a video into Hindi, run the Hindi dubbing app, or says "hindi dub", "video ko Hindi me dub karo", "dubbing app".
---

# Hindi Dubber (free, local)

`app/` is a small FastAPI + single-page app around the Apache-2.0
`open-dubbing` pipeline. The core toolchain runs fully offline: no account, no
paid service. Voice-over uses **one free Gemini key** (`GEMINI_API_KEY` secret
or a local `.gemini_key`) to get a natural Hindi dub instead of robotic Edge
TTS; without the key it falls back automatically.

## Engines and free quota

Order: **Gemini 3.8 Flash-Lite TTS → Chatterbox (Hindi) → Edge TTS**.

| Engine | What it needs | Free limit |
| :--- | :--- | :--- |
| Gemini TTS | `GEMINI_API_KEY` | 10 requests/day per model (3 RPM) |
| Chatterbox | local model, no key | unlimited, CPU-slow (Phase 2) |
| Edge TTS | nothing | unlimited, robotic |

- One 1–3 minute reel with 1–2 speakers = **one Gemini request** (group cap
  `3500` chars / `480` s, scene gap `8` s).
- The engine is chosen **before** the job starts and never switched mid-video.
  If the whole video's requests do not fit in the remaining quota, the whole
  video goes to one fallback engine — no half-Gemini/half-Edge mix.
- Used requests are counted in `data/gemini_tts_usage.json` (best effort; a
  fresh GitHub runner starts from zero).
- Gemini safety filters can refuse adult/violent dialogue. When that happens the
  job falls back to NLLB translation + Chatterbox/Edge voice instead of dying.


## Start / stop

```bash
hindi-dub start            # http://127.0.0.1:8410
hindi-dub start --tunnel   # + public https://<name>.trycloudflare.com URL
hindi-dub status           # health + job stats + tunnel URL
hindi-dub stop
```

First time only (creates `venvs/dubbing` and downloads ~5 GB of models):

```bash
bash scripts/install_dubbing.sh --with-models
# optional free fallback voice (own venv, ~3 GB):
bash scripts/install_dubbing.sh --with-chatterbox
```

The Gemini key comes from the `GEMINI_API_KEY` GitHub secret (already wired in
the workflow) or a local `.gemini_key` file in the repo root. Never commit it.

Logs: `/tmp/opencode/hindi_dub.log` · PID: `/tmp/opencode/hindi_dub.pid` ·
tunnel URL: `/tmp/opencode/hindi_dub_url.txt`.

The app starts by itself after a server restart: `setup.sh` runs
`hindi-dub start --tunnel` when `venvs/dubbing` exists, and
`scripts/opencode-watchdog.sh` (`ensure_dubbing_app`) health-checks port 8410
every 15 s and restarts the app + tunnel if it died. Jobs are re-read from
`data/jobs/<id>/job.json`, so finished videos stay downloadable.

## What one job does

1. `detect` — Whisper votes over three windows (12 %, 45 %, 78 %) to find the
   spoken language, then maps Whisper's ISO code to NLLB's (`ara→arb`,
   `nep→npi`, …). The UI picker forces a language; `auto` is the default.
2. `prepare` — demucs splits vocals from background music; pyannote finds who
   speaks when (local models, no HF token).
3. `stt` — faster-whisper transcribes every utterance.
4. `gender` — age/gender per speaker so children get a child voice.
5. `translate` — Gemini (when the key is set) turns each line into spoken,
   casual Hinglish in the exact dub style; NLLB-600M + the slang pass in
   `app/lexicon.py` is the offline fallback.
6. `voices` + `tts` — natural voice via **Gemini TTS** first (scene batched,
   one request per 1–3 min reel), then **Chatterbox** in its own venv, then
   Edge TTS Hindi voices as the invisible last resort. One engine per video.
7. `mix` + `render` — Hindi speech over the original music → `dubbed_video_hin.mp4`.

## UI features

- Upload a file or paste a link (yt-dlp), optional source-language picker.
- Live progress per stage, job history.
- Voice studio: preview every Hindi voice.
- Line editor: fix any translation or change a speaker's voice, then re-render
  only the changed lines.

## Limits and notes

- CPU-only VM: roughly 3–4× the clip length (2 min → ~7 min, 6 min → ~24 min),
  longer for the first run while models load. One job at a time
  (`DUB_MAX_MINUTES`, default 60 — a 10 min video needs ~40 min).
- Models: faster-whisper-medium, NLLB-200-distilled-600M, wav2vec2 age/gender,
  pyannote segmentation-3.0 + wespeaker, demucs htdemucs.
- `edge-tts` must be 7.4.2 or newer; the 6.1.12 pin from open-dubbing gets
  HTTP 403 from Microsoft. The installer upgrades it on purpose.
- Job data lives in `data/jobs/<id>/` and is gitignored. Media is never pushed
  to GitHub; share output through the local file server + Cloudflare tunnel.
