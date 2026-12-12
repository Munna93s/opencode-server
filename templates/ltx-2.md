# LTX-2 — source & attribution

Installed: 2026-12-12 (code only)
Source: https://github.com/Lightricks/LTX-2
Weights: https://huggingface.co/Lightricks/LTX-2.5 and https://huggingface.co/Lightricks/LTX-2.3
Licence: LTX-2 Community License (see the repo's `LICENSE-2`); the Gemma text encoder stays under
Google's Gemma licence. Model terms must be accepted on Hugging Face per account.

## What was installed

| Piece | Where |
| --- | --- |
| Skill (how to run it, what is missing) | `skills/ltx-2`, restored to `~/.config/opencode/skill/ltx-2` |
| Repo clone (CLI, docs, prompts) | `~/LTX-2`, cloned by the `LTX-2` block in `setup.sh` (`WITH_LTX2=0` skips it) |

**No Python deps and no weights were installed.** `uv sync` pulls torch 2.13 + CUDA 13.2 (~5+ GB)
and the LTX-2.5 weights are ~66 GiB, gated. This runner is CPU-only `ubuntu-latest` (4 vCPU, 16 GB,
no `nvidia-smi`), so a 22B DiT cannot denoise here at any useful speed — downloading either would
only fill the disk.

## Where it can run

- Hosted playground: https://console.ltx.video/playground (linked from the repo README).
- A machine with an NVIDIA GPU, 24 GB+ VRAM for the distilled pipeline, more for DFR / 4K:

```bash
cd ~/LTX-2
uv sync --extra natten        # natten is the fast DiffVAE decode, Linux + CUDA only
hf auth login
hf download Lightricks/LTX-2.5 \
    diffusion_models/ltx-2.5-22b-distilled-transformer-bf16.safetensors \
    text_encoders/gemma4-12b-with-proj-ltx-2.5-bf16.safetensors \
    vae/ltx-2.5-video-vae-bf16.safetensors \
    vae/ltx-2.5-audio-vae-bf16.safetensors \
    latent_upscale_models/ltx-2.5-latent-spatial-upscaler-x2-bf16-1.0.safetensors \
    --local-dir models/ltx-2.5
```

If VRAM is tight: `--quantization fp8-cast --offload cpu`.

There is also `modal_gpu.py` in this repo for rented GPU runs; LTX is the kind of job to point at it
rather than at the runner.
