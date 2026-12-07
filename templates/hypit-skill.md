# Source / attribution: hypit skill

- Repository: <https://github.com/hypit-ai/hypit>
- Website / docs: <https://hypit.ai> · Quickstart <https://hypit.ai/quickstart/>
- Installed: 2026-12-07 with `npx skills add hypit-ai/hypit -g`
  (commit `c9e204415253734f522aac392c40fc944ffd2812`)
- Vendored copy: `skills/hypit/` (71 files: SKILL.md + references + examples).
- Restored at server start to `~/.config/opencode/skill/hypit` by `setup.sh`.

Hypit is a skill that lets a coding agent (Claude Code, Codex, OpenCode) clone a
viral video into a full, editable workflow — footage, captions, B-roll and
effects — and re-run it as many variants. It authors compositions in SVML/SVS
and renders them with headless Chromium + ffmpeg, with optional WhisperX word
alignment and face/bbox tracking.

## What is vendored

The skill is prompt/reference material only (Markdown references plus a few
example `.svml` / `.svs` / `.svrun` and one example `.ts`). It ships no
executable payload and runs nothing at install time.

## What is NOT installed automatically

- The `@hypit/hypit` CLI (npm) is installed globally by `setup.sh` step [4/8]
  (installed 2026-12-07 as `@hypit/hypit` v0.3.7). It allows install scripts for
  exactly two native deps (`koffi`, `esbuild`) and skips the install if `hypit`
  is already on PATH.
- ffmpeg is already present on this server.
- Node.js >= 22.15 is required and present (v24.x).
- Generated media needs a model/credential service: HypiHub (hosted) or a
  BYOK provider/API key. The skill itself is free; model calls are billed by
  the chosen service. A workflow can also render code-only visuals with no
  generation model and no model charges.

## Which tool for which job

Both stay installed. Hypit **authors** a composition (scene per beat, timing,
semantic layout, reference-video structure cloning, browser capture). For
editing existing footage — cuts, trim, transitions, colour, audio mix, native
caption tracks, 9:16 export — use the `artcraft-editors` skill (FilmCraft);
for motion-graphic comps use EffectCraft, for covers/stills use PhotoCraft.
Typical reel: Hypit composes → FilmCraft assembles/captions/exports →
PhotoCraft makes the cover. Full table: `templates/video-toolchain.md`.

## Free-only route (default on this server)

`scripts/hypit-free.sh <project-dir>` scaffolds a project that renders with no
paid API at all:

| Endpoint | What it does | Cost |
|---|---|---|
| `html.local` | Renders authored HTML/CSS/SVG visuals to frames via headless Chrome | free |
| `media.local` | ffmpeg/ffprobe probe, cut, mux, encode, audio mix | free |
| `image.opencv.local` | Local OpenCV resize/crop/composite (uv venv) | free |

The script deliberately adds **no `hypihub.*` endpoint**, so no paid model can be
selected by accident. Chrome is reused from the system (`/usr/bin/google-chrome`)
instead of downloading the managed headless shell. Safe to re-run; it never
overwrites an existing profile.

What still works free: captions, motion graphics, text cards, timings, cuts,
transitions, supplied footage/photos/music, ffmpeg export, and re-creating a
reference video's edit structure with your own material.
What needs a provider/credential: generated images, generated video, TTS/voice
cloning, face swap, lip-sync. Add one only when the user asks.

## Safety notes (Snyk audit of the skill, 2026-12-04)

Snyk rated the skill "HIGH" on four issues that are inherent to how it works,
not malware:
- W007 (HIGH) — the recommended HypiHub login passes a one-time `<code>#<state>`
  through the model context. Treat that code as a secret; don't paste live
  credentials into shared chats.
- W011 (MEDIUM) — it reads user-supplied reference videos/links (via yt-dlp)
  and captured pages. Only point it at URLs you trust (indirect prompt-injection
  risk).
- W012 (MEDIUM) — optional Hugging Face mirror `hf-mirror.com` for WhisperX
  weights. Prefer the official `huggingface.co` unless a mirror is needed.
- W013 (MEDIUM) — it may run global npm installs / update itself. Review the
  command before accepting it.

## Legal / copyright

"Clone any viral video" means using a reference as a workflow template — which
can include someone else's footage, face or voice. Only publish clones of
material you own or are licensed to use. Do not impersonate real people.
