# Hindi Dubber — free "any language → Hindi" dubbing app

`app/` turns a video in any language into a Hindi-dubbed video. It is built on
the open-source `open-dubbing` pipeline and only free components:

| Step | Component | License | Runs on |
|---|---|---|---|
| Language detect + transcript | faster-whisper (medium) | MIT | CPU (int8) |
| Speaker diarization | pyannote segmentation-3.0 + wespeaker | MIT | CPU |
| Age / gender per speaker | `audeering/wav2vec2-large-robust-24-ft-age-gender` | MIT | CPU |
| Music / vocal split | demucs `htdemucs` | MIT | CPU |
| Translation | NLLB-200-distilled-600M | CC-BY-NC-4.0 | CPU |
| Hindi voices | Microsoft Edge TTS (Madhur / Swara + pitch variants) | free, no key | network |
| Web app | FastAPI + vanilla JS | — | local |

No account, no API key, no paid API.

## Auto-start and restart-proofing

The app is part of the normal server boot:

- `.github/workflows/server.yml` sets `WITH_DUBBING: "1"`, caches
  `~/.cache/huggingface` + `models/pyannote` (`dubbing-models-v1`), then runs
  `setup.sh`, so a fresh runner restores the ~5 GB models from cache instead of
  downloading them again.
- `setup.sh` starts the app with `hindi-dub start --tunnel` as soon as
  `venvs/dubbing` exists — but only when it is not already healthy.
- `scripts/opencode-watchdog.sh` gained `ensure_dubbing_app`: every 15 s it
  checks `http://127.0.0.1:8410/api/health` and restarts a dead app plus its
  tunnel. A healthy instance is never touched, so a running dub job is not
  interrupted.

Jobs survive restarts: `data/jobs/<id>/job.json` is re-read on boot, so finished
outputs stay downloadable and a half-done job can be re-rendered.

## Quick start

```bash
# one-time: isolated Python 3.11 venv + ~5 GB models
bash scripts/install_dubbing.sh --with-models
# or: WITH_DUBBING=1 bash setup.sh

hindi-dub start              # http://127.0.0.1:8410
hindi-dub start --tunnel     # public trycloudflare URL
hindi-dub status
hindi-dub stop
```

Then open the page, drop a video (mp4/mkv/mov/webm) or paste a YouTube /
Instagram link, pick **Auto-detect** (default) or a specific source language,
and press **Dub shuru karo**.

## API (same server)

```bash
curl -s localhost:8410/api/health
curl -s localhost:8410/api/languages
curl -s -X POST localhost:8410/api/jobs \
  -F file=@input.mp4 -F title="my clip" -F language=auto
curl -s localhost:8410/api/jobs/<id>
curl -s localhost:8410/api/jobs/<id>/utterances
```

Output per job: `data/jobs/<id>/out/dubbed_video_hin.mp4`,
`dubbed_audio_hin.mp3`, the Hindi SRT and `utterance_metadata_hin.json`.

## How it is put together

```
app/
  server.py        FastAPI routes (upload / link, jobs, line editor, voices)
  jobs.py          one-at-a-time background worker, job.json state
  engine.py        open-dubbing wiring + language detect + slang-aware NLLB
  lexicon.py       English strong-language → Hindi pass, "needs review" flags
  tts_edge.py      Edge TTS Hindi voices + pitch-shift variants
  voices.py        16-voice catalogue and per-speaker assignment
  config.py        paths, model names, stage labels
  static/index.html  the whole UI (single file)
```

Source language is resolved in `engine.py::_resolve_source_language`:
`auto` samples three windows (12 %, 45 %, 78 % of the file) with Whisper and
takes the majority vote, so intros/music cannot decide the language; the result
is mapped through `NLLB_ALIASES` (`ara→arb`, `fas→pes`, `msa→zsm`, `nep→npi`,
`swa→swh`, `fil→tgl`, …) and checked against NLLB's `(source, hin)` pairs. The
resolved code is stored on the job so a re-render does not detect again.
Hindi sources are rejected with a clear message.

All 40 offered source languages map to a real NLLB code; the picker is
validated by `tests/`-style checks against `get_language_pairs()`.

## Verified behaviour

Measured on this CPU-only VM (4 cores):

| Check | Result |
|---|---|
| Music preserved | Original speech gaps −16.4 dBFS, dubbed gaps −17.7 dBFS, TTS-only stems −30.9 dBFS → music survives the mix |
| Two speakers | 117 s episode → 2 clusters: Male 34.6 → `male_1`, Female 46.0 → `female_1`, 21 lines, no mixing |
| Long video | 6 min 16 s / 39 MB (two episodes concatenated) → 74 lines, 10 speaker clusters, 10 distinct voices, output 375.8 s, finished in 23.7 min |
| Browser UI | Chromium (Playwright): upload, language picker, job start, video playback (HTTP 200), Lines tab edit → save → re-render |
| All languages | 40/40 picker languages have a valid `(code, hin)` pair; real sentences in 25 languages across 9 scripts all produced Devanagari Hindi |
| Restart | `hindi-dub stop` → watchdog restored the app in ~6 s, all jobs and the 23 MB output still served, dub jobs survive |

## Bugs fixed after the first build

- `open-dubbing` installs `edge-tts==6.1.12`; Microsoft now returns **HTTP 403**
  for it. The installer upgrades to `edge-tts>=7.4.2` (API compatible).
- The NLLB snapshot was downloaded without `*.bin`, leaving a model folder that
  looked complete but had no weights (`'NoneType' object has no attribute
  'endswith'`). The installer now includes `*.bin` / `*.safetensors`.
- `Job.save()` wrote a shared `job.json.tmp`, so the API thread and the worker
  could race and crash with `FileNotFoundError`. Temp names are now unique.
- Source language was hard-coded to English; it is now auto-detected, with a
  manual picker in the UI and an `/api/languages` list.
- Auto-detect only read the first 30 s and returned raw Whisper ISO codes, so
  Arabic/Persian/Malay/Nepali/Swahili (`ara`, `fas`, `msa`, `nep`, `swa`) were
  rejected even though NLLB supports them. Fixed with a 3-window majority vote
  plus `NLLB_ALIASES`.
- The page requested `/favicon.ico` and logged a 404; it now ships an inline
  SVG icon.
- A dubbing setup was lost on every server restart (no cache, `WITH_DUBBING`
  unset). Fixed in the workflow, `setup.sh` and the watchdog.
- `hindi-dub stop` could act on a stale pid: `setsid` forks, so `$!` was not the
  uvicorn pid. The script now resolves the real pid from the process table.
- `pgrep -f` / `pkill -f` matched the invoking shell whenever its command line
  mentioned the app, so a stop could kill the caller too. Signals now go only to
  processes whose `comm` is `python` (the app) or `cloudflared` (the tunnel).
- `hindi-dub restart` dropped the public tunnel and left no URL; it now keeps a
  published tunnel and re-creates it.

## Limits

- CPU-only server (4 cores, 15 GB RAM): one job at a time, default max 30 min
  (`DUB_MAX_MINUTES`, default 60). Measured: a 2 min episode takes ~7 min (3.5×), a
  6 min 16 s episode takes ~24 min (3.8×). Most of it is demucs + pyannote.
- Hindi has two real Edge voices (Madhur + Swara); the other fourteen are
  pitch/tempo variants, so up to 7 speakers per gender get their own voice.
  Children are pitched-up adult voices because no free Hindi child TTS exists.
- Media stays local (`data/`, `venvs/`, `models/` are gitignored). Share files
  through the local HTTP server + Cloudflare quick tunnel, never GitHub.
