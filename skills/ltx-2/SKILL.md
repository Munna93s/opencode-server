---
name: ltx-2
description: LTX-2 / LTX-2.5 — Lightricks' open audio+video generation model (DiT, 22B, open weights on Hugging Face). Use when the user asks about LTX, LTX-2, LTX-2.5, "Lightricks video model", text/image-to-video with audio, the ltx-pipelines / ltx-core / ltx-trainer Python packages, or running LTX locally vs the hosted playground. Also use before promising an LTX render on this machine: it needs an NVIDIA GPU, and this box is CPU-only.
---

# LTX-2 (Lightricks)

Repo cloned at **`~/LTX-2`** (from https://github.com/Lightricks/LTX-2, `main`).

What it is: a DiT-based audio-video foundation model — synchronized audio + video in one model,
22B params, multiple pipelines (distilled / DFR / IC-LoRA / dub / upscale). Weights live on
Hugging Face (`Lightricks/LTX-2.5`, `Lightricks/LTX-2.3`), **gated**: accept the terms on the model
page, then `hf auth login` with a Read token ("read gated repos" scope for fine-grained tokens).

## State of this machine (checked 2026-12)

`setup.sh` (the `LTX-2` block) clones `https://github.com/Lightricks/LTX-2.git` to `~/LTX-2`
depth-1 on every boot unless `WITH_LTX2=0`, so the code and docs are always available. Only the
code is installed — nothing else:

| Piece | Status |
| --- | --- |
| Repo `~/LTX-2` | cloned by `setup.sh`, ~7 MB |
| Python deps (`uv sync`) | **not installed** — pulls torch cu132 + CUDA libs (~5+ GB), useless without a GPU |
| Weights (~66 GiB for LTX-2.5) | **not downloaded** — needs a gated HF token, and 72 GB free disk would be nearly filled |
| GPU | **none.** `nvidia-smi` is absent, 4 vCPU, 15 GB RAM → local inference is not possible here. This runner is CPU-only `ubuntu-latest` |

Do not claim an LTX video was rendered on this box, and do not start `uv sync` or a 66 GiB
download without asking — on CPU the 22B model cannot denoise in 15 GB of RAM.

## What to do instead

1. **Hosted**: `https://console.ltx.video/playground` (linked from the repo README) for prompt →
   video + audio without any GPU.
2. **Real local install** on a machine with an NVIDIA GPU (24 GB+ VRAM for distilled, more for
   DFR/4K):

   ```bash
   cd ~/LTX-2
   uv sync --extra natten          # natten = fastest DiffVAE decode, Linux + CUDA only
   hf auth login
   hf download Lightricks/LTX-2.5 \
       diffusion_models/ltx-2.5-22b-distilled-transformer-bf16.safetensors \
       text_encoders/gemma4-12b-with-proj-ltx-2.5-bf16.safetensors \
       vae/ltx-2.5-video-vae-bf16.safetensors \
       vae/ltx-2.5-audio-vae-bf16.safetensors \
       latent_upscale_models/ltx-2.5-latent-spatial-upscaler-x2-bf16-1.0.safetensors \
       --local-dir models/ltx-2.5
   ```

   Then `uv run python -m ltx_pipelines.distilled --transformer-path ... --output-path out.mp4 --prompt "..."`
   (full argument list in `~/LTX-2/README.md`). Tight on VRAM: add `--quantization fp8-cast --offload cpu`.
3. **Prompt writing** still works here: this model responds to one continuous natural-language
   description (shot, subject, action, dialogue in quotes, camera, lighting). Write the prompt
   locally, render on the GPU box or the playground.

## Reading the repo offline

- `~/LTX-2/README.md` — quick start, pipelines, full model list
- `~/LTX-2/MODELS-LTX-2.3.md` — 2.3 checkpoints, upscalers, LoRAs
- `~/LTX-2/packages/ltx-pipelines/docs/` — install, pipelines, optimization, HDR
- `~/LTX-2/packages/ltx-trainer/` — LoRA / fine-tune path

Related local skills: `comfyui` (workflow runner), `opensora`, `facefusion`.
