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

## Restored automatically (core tier)

| Skill | Needs | Restored by |
| --- | --- | --- |
| `cinematic-film` | `skia-python`, `numpy`, `pillow`, `scipy`, `libEGL`/`libGL`, `espeak-ng`, ffmpeg | pip user-site + apt |
| `ocr`, `car-reel-style` | `tesseract-ocr` (+ eng, hin), `pytesseract` | apt + pip |
| `watch-video`, `creator-seo`, `ortha-clipper`, `neonclipping` | `yt-dlp`, `youtube-transcript-api`, `instaloader`, `gallery-dl`, `defusedxml` | pip user-site |
| `beyondgtaclips`, `ortha-clipper` | `opencv-python-headless` (frame work) | pip user-site |
| `creator-seo` | `jq`, `imagemagick` (`convert`) | apt |
| any AV skill | `ffmpeg`/`ffprobe` with libx264, loudnorm, sidechaincompress | runner image (already present) |
| `ltx-2` | repo clone `~/LTX-2` (code + docs only) | git clone in the script |

Check any time without installing anything:

```bash
bash scripts/restore-cpu-tools.sh --verify
```

It prints `ok`/`MISSING` for every import and binary, then exits non-zero if something is
missing — that is the check to run before promising a render.

## Opt-in tiers

```bash
bash scripts/restore-cpu-tools.sh --with-remotion   # remotion-starter/node_modules (npm install)
bash scripts/restore-cpu-tools.sh --with-ollama     # ollama + qwen2.5vl:3b, qwen2.5:7b,
                                                   # qwen2.5-coder:7b, llama3.1:8b (~15 GB)
bash scripts/restore-cpu-tools.sh --all             # both
```

`setup.sh` runs `--all` when the environment sets `FULL_CPU_RESTORE=1`; the default stays
core so a session starts fast.

Note: `config/opencode.json` lists those Ollama models as the local/unlimited fallback. They
are **not** present on a default boot, so those `/model` entries fail until the
`--with-ollama` tier is installed.

## Not restored automatically (heavy, own installer)

Each of these is a multi-GB clone/venv and lives outside git (see `.gitignore`):

| Stack | Installer | Size | Runs on CPU? |
| --- | --- | --- | --- |
| ComfyUI | `scripts/comfyui_face_setup.sh` | ~2 GB + models | yes, very slow |
| FaceFusion | `scripts/comfyui_face_setup.sh` | ~1 GB | yes, very slow |
| NeonClipping | `setup.sh` [8/8] | ~1 GB | yes, slow |
| Hindi dubbing | `scripts/install_dubbing.sh` (already run by the workflow with `WITH_DUBBING=1`) | 5.2 GB | yes |
| OpenMontage | `scripts/install_openmontage.sh` | ~1 GB | yes |
| Lemo-Opuscar | `scripts/install_lemo_opuscar.sh` | ~1 GB | yes |
| OpenCut / Open-Sora / Open-Sora-classic | repo clones, see their skills | GBs | OpenCut yes, Open-Sora impractical |

The Hindi dubbing app *is* restored on boot (the workflow passes `WITH_DUBBING=1`), including
its 5 GB of models via `actions/cache`. Its venv (`venvs/dubbing`, Python 3.11) keeps
`faster_whisper`, `ctranslate2`, `torchaudio`; `chatterbox` and `indic_transliteration` are
not in it, so the app falls back to Edge TTS — expected, not a bug.

## Do not

- Do not `pip install` skill deps system-wide outside this script: the next boot loses them.
- Do not add `--break-system-packages` blindly; the script only retries with it when pip
  reports an externally-managed environment.
- Do not expect LTX-2 to render here. `~/LTX-2` is code only — the 22B model needs a GPU and
  ~66 GiB of gated weights. See `skills/ltx-2/SKILL.md` and `templates/ltx-2.md`.
