# CPU toolchain — what comes back on every boot, and what does not

Last verified: 2026-12-12 on this runner (4 vCPU, 16 GB, **no GPU**).

## Why this exists

Each session starts on a fresh runner: `$HOME` is rebuilt, so anything installed by hand
(pip packages, apt packages, clones in `~/`) is gone unless `setup.sh` puts it back. Two
mechanisms do that now:

1. `setup.sh` copies `skills/`, `tools/`, `scripts/`, `config/` into `~/.config/opencode`
   — that is how the 155 vendored skills (including `cinematic-film` and `ltx-2`) return.
2. `scripts/restore-cpu-tools.sh` (called by `setup.sh`, idempotent, ~30 s cold / ~6 s warm)
   installs the dependency layer for every CPU skill.

`setup.sh` intentionally `exit 0`s after the "essentials" block, so the old
`[1/8]`–`[8/8]` full restore (245 apt packages, 98 pip packages, ComfyUI, FaceFusion,
neonclipping, …) no longer runs automatically. The script below replaces it for CPU work.

## Restored automatically (default tier)

Everything below installs on every boot; already-present pieces are skipped, so a warm
run takes seconds. `SKIP_HEAVY_STACKS=1` skips the last block; `--core-only` skips
Remotion/Ollama/stacks for a fast start.

| Skill / stack | Needs | Restored by |
| --- | --- | --- |
| `cinematic-film` | `skia-python`, `numpy`, `pillow`, `scipy`, `libEGL`/`libGL`, `espeak-ng`, ffmpeg | pip user-site + apt |
| `ocr`, `car-reel-style` | `tesseract-ocr` (+ eng, hin), `pytesseract` | apt + pip |
| `watch-video`, `creator-seo`, `ortha-clipper`, `neonclipping` | `yt-dlp`, `youtube-transcript-api`, `instaloader`, `gallery-dl`, `defusedxml` | pip user-site |
| `beyondgtaclips`, `ortha-clipper` | `opencv-python-headless` (frame work) | pip user-site |
| `creator-seo` | `jq`, `imagemagick` (`convert`) | apt |
| any AV skill | `ffmpeg`/`ffprobe` with libx264, loudnorm, sidechaincompress | runner image (already present) |
| `remotion` (starter) | `remotion-starter/node_modules` | `npm install` (cached, see below) |
| rate-limit / vision fallback | ollama binary + `qwen2.5:7b` + `qwen2.5vl:3b` | ollama installer + pull (cached) |
| `openmontage` | `~/OpenMontage` clone + venv + piper-tts | `scripts/install_openmontage.sh` |
| `lemo-opuscar` | `~/lemo-opuscar` + deps (Node, Playwright Chromium) | `scripts/install_lemo_opuscar.sh` |
| `neonclipping` | `neonclipping/` clone + venv (`requirements-neonclipping.txt`) | `scripts/install_neonclipping.sh` |
| `opencut` | `OpenCut/` + `OpenCut-classic/` clones, proto/bun, app deps | `scripts/install_opencut.sh` |
| `ltx-2` | repo clone `~/LTX-2` (code + docs only) | git clone in the script |

The two Ollama models are the ones that are actually wired up: `qwen2.5:7b` is the last
entry in `config/rate-limit-fallback.json` (the no-key fallback after Big Pickle and the
other cloud free models) and `qwen2.5vl:3b` is the image-vision REST fallback. The other
two models in `config/opencode.json` (`qwen2.5-coder:7b`, `llama3.1:8b`) are manual picks
only — pull them with `--with-ollama`, or set `FULL_CPU_RESTORE=1` so `setup.sh` does.

`~/.ollama/models` and `remotion-starter/node_modules` are in the workflow's
`actions/cache` (`cpu-toolchain-v1`), so only the first boot downloads them.

Check any time without installing anything:

```bash
bash scripts/restore-cpu-tools.sh --verify
```

It prints `ok`/`MISSING` for every import and binary, then exits non-zero if something is
missing — that is the check to run before promising a render.

## Flags

```bash
bash scripts/restore-cpu-tools.sh --core-only     # apt+pip core only (fastest start)
bash scripts/restore-cpu-tools.sh --with-ollama   # also pull qwen2.5-coder:7b + llama3.1:8b
bash scripts/restore-cpu-tools.sh --all           # default tier + the two extra ollama models
SKIP_HEAVY_STACKS=1 bash scripts/restore-cpu-tools.sh   # skip OpenMontage/Lemo/NeonClipping/OpenCut
```

`setup.sh` runs the full default tier; `FULL_CPU_RESTORE=1` adds `--with-ollama`. The old
`--with-remotion` flag is still accepted (Remotion is in the default tier now).

## Not restored automatically (still below the `exit`, on purpose)

Each of these is a multi-GB clone/venv and lives outside git (see `.gitignore`). They stayed
down when the CPU toolchain moved up — ComfyUI was called out explicitly, and the other two
are the same shape (GPU-first stacks whose only CPU path here is impractical):

| Stack | Installer | Size | Runs on CPU? |
| --- | --- | --- | --- |
| ComfyUI | `scripts/comfyui_face_setup.sh` | ~2 GB + models | yes, very slow |
| FaceFusion | `scripts/comfyui_face_setup.sh` | ~1 GB | yes, very slow |
| Open-Sora | `setup.sh` block after [8/8] | ~2 GB venv + weights | impractical — video diffusion on 4 vCPU |

Hindi dubbing is restored separately (the workflow passes `WITH_DUBBING=1`), including its
5 GB of models via `actions/cache`. Its venv (`venvs/dubbing`, Python 3.11) keeps
`faster_whisper`, `ctranslate2`, `torchaudio`; `chatterbox` and `indic_transliteration` are
not in it, so the app falls back to Edge TTS — expected, not a bug.

## Do not

- Do not `pip install` skill deps system-wide outside this script: the next boot loses them.
- Do not add `--break-system-packages` blindly; the script only retries with it when pip
  reports an externally-managed environment.
- Do not expect LTX-2 to render here. `~/LTX-2` is code only — the 22B model needs a GPU and
  ~66 GiB of gated weights. See `skills/ltx-2/SKILL.md` and `templates/ltx-2.md`.
