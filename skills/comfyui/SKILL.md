---
name: comfyui
description: Use the locally installed ComfyUI on this server to run image/video generation workflows through its node UI or API. Covers the isolated venv, starting the server, model folders, headless API workflow submission and CPU-only operation. Use when the user asks to run ComfyUI, start its web UI, generate images/videos with a ComfyUI workflow, or says "ComfyUI", "comfy", "run this workflow".
---

# ComfyUI (local install)

ComfyUI lives at `./ComfyUI/` in the repo root (git-ignored, recreated by
`setup.sh` step [7/8]). Its dependencies are in `./ComfyUI/venv` — **never**
install them system-wide: they pull `torch`, `torchvision` and a different
`numpy`/`Pillow` stack that would break the server toolchain.

This VM has no NVIDIA GPU, so runs are CPU-only unless the user provides a GPU
host. Expect slow generations and use small workflows/resolutions.

## Paths

- App: `./ComfyUI/main.py`
- Python: `./ComfyUI/venv/bin/python`
- Pins: `./requirements-comfyui.txt`
- Models: `./ComfyUI/models/` (`checkpoints`, `loras`, `vae`, `controlnet`, …)
- Inputs/outputs: `./ComfyUI/input/`, `./ComfyUI/output/`

By default `setup.sh` downloads no model weights. Place `.safetensors` files in the
matching `models/` subfolder before running a workflow. One optional checkpoint is
supported: `COMFYUI_DOWNLOAD_MODELS=1 bash setup.sh` fetches SD 1.5
(`v1-5-pruned-emaonly.safetensors`, ~4.3 GB, free weights from
`runwayml/stable-diffusion-v1-5`) into `models/checkpoints/`. It stays local —
`ComfyUI/` is gitignored. Verified 2026-11-28 for the `ai-car-prompts` skill:
512x512, 20 steps, euler/normal, CPU-only ≈ 3 min per image (4 vCPU, 15 GB RAM).

## Face consistency + outfit (InstantID / ControlNet / IP-Adapter)

Installed 2026-11-29 for "same face, new image / new outfit" work. Opt-in mirror:

```bash
COMFYUI_DOWNLOAD_FACE_MODELS=1 bash setup.sh
# or re-run just the downloader (safe: skips complete files, resumes partials):
bash scripts/comfyui_face_setup.sh
```

Custom nodes: `ComfyUI/custom_nodes/ComfyUI_InstantID` (cubiq) and
`ComfyUI/custom_nodes/ComfyUI_IPAdapter_plus` (cubiq). ControlNet nodes are core.
Deps in the isolated venv: `insightface`, `onnxruntime`, `opencv-python-headless`.

Local models (all gitignored under `ComfyUI/models/`):

| File | Folder | Purpose |
|---|---|---|
| `sd_xl_base_1.0.safetensors` | `checkpoints/` | SDXL base — InstantID is SDXL-only |
| `ip-adapter.bin` | `instantid/` | InstantID identity adapter |
| `diffusion_pytorch_model.safetensors` | `controlnet/instantid/` | InstantID controlnet |
| `antelopev2/*.onnx` | `insightface/models/` | Face embeddings (not `buffalo_l`) |
| `CLIP-ViT-H-14-laion2B-s32B-b79K.safetensors` | `clip_vision/` | IP-Adapter image encoder |
| `ip-adapter-plus_sdxl_vit-h.safetensors` | `ipadapter/` | Outfit/style reference for SDXL |
| `ip-adapter_sdxl_vit-h.safetensors` | `ipadapter/` | Weaker SDXL IP-Adapter |
| `control_v11p_sd15_openpose.pth` | `controlnet/` | Pose control for SD1.5 |
| `ip-adapter_sd15.safetensors`, `ip-adapter-faceid-plusv2_sd15.bin` (+ LoRA) | `ipadapter/`, `loras/` | SD1.5 FaceID fallback faces |

Ready-to-open workflows are in `ComfyUI/user/default/workflows/`:
- `InstantID_basic.json` — one reference face → new portrait.
- `InstantID_posed.json` — face reference + separate pose reference.
- `InstantID_IPAdapter.json` — face reference + outfit/style reference (the
  "new dress on my model" workflow). Load it in the UI, replace both `LoadImage`
  nodes with the user's face photo and dress reference, set CFG ~4.5 and
  resolution ~1016x1016 (InstantID dislikes exact 1024), then Run.

Consent: only use faces the user is allowed to edit. All generated media stays
local (`ComfyUI/output/`); never push it to GitHub. CPU VM: SDXL 1016x1016/30
steps is much slower than SD1.5 — test at 512x512/10 steps first.

## Verify / diagnose

```bash
./ComfyUI/venv/bin/python ./ComfyUI/main.py --help
(cd ComfyUI && venv/bin/python -c "import torch, comfy; print(torch.__version__)")
```

## Start the web UI (always use the safe wrapper)

From the repo root:

```bash
scripts/comfyui_safe.sh start          # detached, low priority, OOM-safe
scripts/comfyui_safe.sh status
scripts/comfyui_safe.sh stop           # kills only its own recorded PID group
```

Then open `http://localhost:8188`. Extra `main.py` flags can be appended to
`start` (for example `scripts/comfyui_safe.sh start --port 8189`). Omit `--cpu`
only on a host with a supported GPU by editing the wrapper invocation. Other
useful flags: `--reserve-vram <GB>`, `--fp16-unet` / `--bf16-unet` on supported
GPUs, `--disable-xformers`.

**Never** launch ComfyUI with a bare `nohup ... &`, and never clean it up with
name-based `pkill`/`killall`: this VM's OpenCode server, Cloudflare tunnel and
GitHub runner share a session, so a broad kill or an out-of-memory event can
take the whole control plane down. The wrapper puts ComfyUI in its own session,
unsets `RUNNER_TRACKING_ID`, caps CPU threads (`COMFYUI_THREADS`, default 2),
checks `MemAvailable` before starting (`COMFYUI_MIN_FREE_GIB`, default 6), and
sets a high `oom_score_adj` so the kernel kills ComfyUI first instead of the
server. Logs: `/tmp/opencode/comfyui.log`, PID: `/tmp/opencode/comfyui.pid`.
For SDXL/InstantID work set `COMFYUI_MIN_FREE_GIB=12` before `start`.

## Submit a workflow without the UI

ComfyUI exposes a local HTTP API on the same port:

```bash
curl -s http://127.0.0.1:8188/prompt \
  -H 'Content-Type: application/json' \
  -d '{"prompt": <workflow_json>, "client_id": "opencode"}'
```

Use `/history`, `/queue` and `/view?filename=...&type=output` to inspect results.
Generated images/videos stay under `./ComfyUI/output/` and large binaries are
excluded from git by `.gitignore`.

## Reinstalling / fixing the environment

```bash
./ComfyUI/venv/bin/python -m pip install -r requirements-comfyui.txt
```

The upstream, unpinned list is kept at `./ComfyUI/requirements.txt`; the pinned
file in the repo root is the reproducible snapshot used by `setup.sh`.
