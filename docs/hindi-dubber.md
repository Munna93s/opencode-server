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
  voices.py        12-voice catalogue and per-speaker assignment
  config.py        paths, model names, stage labels
  static/index.html  the whole UI (single file)
```

Source language is resolved in `engine.py::_resolve_source_language`:
`auto` calls `SpeechToText.detect_language()` (Whisper, ISO 639-3), then checks
that NLLB supports `(source, hin)`, and the resolved code is stored on the job
so a re-render does not detect again.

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

## Limits

- CPU-only server (4 cores, 15 GB RAM): one job at a time, default max 30 min
  (`DUB_MAX_MINUTES`). Short clips finish in roughly 1–3× their duration.
- Hindi has two real Edge voices; the other ten are pitch/tempo variants.
  Children are pitched-up adult voices because no free Hindi child TTS exists.
- Media stays local (`data/`, `venvs/`, `models/` are gitignored). Share files
  through the local HTTP server + Cloudflare quick tunnel, never GitHub.
