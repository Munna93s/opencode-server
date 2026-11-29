#!/usr/bin/env bash
# ComfyUI face-consistency stack: InstantID + ControlNet + IP-Adapter.
# All models are large and stay local inside ./ComfyUI/ (gitignored).
# Safe to re-run: curl resumes partial downloads.
set -u

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
C="$ROOT/ComfyUI"
PY="$C/venv/bin/python"

fetch() {
  local url="$1" dest="$2" expect="$3"
  mkdir -p "$(dirname "$dest")"
  if [ -f "$dest" ] && [ "$(stat -c %s "$dest")" -ge "$expect" ]; then
    echo "  already: $dest"
    return 0
  fi
  echo "  fetching: $(basename "$dest") (~$((expect / 1000000)) MB)"
  for try in 1 2 3; do
    curl -fL --retry 3 --retry-delay 2 -C - "$url" -o "$dest" && break
    echo "  retry $try for $(basename "$dest")" >&2
  done
  local got
  got="$(stat -c %s "$dest" 2>/dev/null || echo 0)"
  if [ "$got" -lt "$expect" ]; then
    echo "  WARNING: $(basename "$dest") incomplete ($got < $expect)" >&2
    return 1
  fi
  echo "  ok: $(basename "$dest") ($got bytes)"
}

echo "==> [1/5] python deps (isolated ComfyUI venv)"
"$PY" -m pip install --no-cache-dir insightface onnxruntime opencv-python-headless \
  || echo "WARNING: pip install failed" >&2

echo "==> [2/5] custom nodes"
for n in ComfyUI_InstantID ComfyUI_IPAdapter_plus; do
  if [ ! -d "$C/custom_nodes/$n/.git" ]; then
    case "$n" in
      ComfyUI_InstantID) repo=https://github.com/cubiq/ComfyUI_InstantID.git ;;
      *) repo=https://github.com/cubiq/ComfyUI_IPAdapter_plus.git ;;
    esac
    git clone --depth 1 "$repo" "$C/custom_nodes/$n" \
      || echo "WARNING: clone $n failed" >&2
  fi
done

echo "==> [3/5] models (may take a while; ~16 GB total)"
# SDXL base checkpoint - InstantID is trained for SDXL.
fetch "https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0/resolve/main/sd_xl_base_1.0.safetensors" \
  "$C/models/checkpoints/sd_xl_base_1.0.safetensors" 6900000000
# InstantID IP-Adapter + its controlnet.
fetch "https://huggingface.co/InstantX/InstantID/resolve/main/ip-adapter.bin" \
  "$C/models/instantid/ip-adapter.bin" 1690000000
fetch "https://huggingface.co/InstantX/InstantID/resolve/main/ControlNetModel/diffusion_pytorch_model.safetensors" \
  "$C/models/controlnet/instantid/diffusion_pytorch_model.safetensors" 2500000000
# insightface antelopev2 (needed by InstantID and FaceID IP-Adapters).
fetch "https://huggingface.co/MonsterMMORPG/tools/resolve/main/antelopev2.zip" \
  "$C/models/insightface/antelopev2.zip" 360000000
if [ -f "$C/models/insightface/antelopev2.zip" ]; then
  mkdir -p "$C/models/insightface/models"
  (cd "$C/models/insightface/models" && unzip -oq ../../antelopev2.zip) \
    || echo "WARNING: antelopev2 unzip failed" >&2
fi
# CLIP vision encoder + IP-Adapters (outfit/style reference).
fetch "https://huggingface.co/h94/IP-Adapter/resolve/main/models/image_encoder/model.safetensors" \
  "$C/models/clip_vision/CLIP-ViT-H-14-laion2B-s32B-b79K.safetensors" 2528000000
fetch "https://huggingface.co/h94/IP-Adapter/resolve/main/sdxl_models/ip-adapter_sdxl_vit-h.safetensors" \
  "$C/models/ipadapter/ip-adapter_sdxl_vit-h.safetensors" 250000000
fetch "https://huggingface.co/h94/IP-Adapter/resolve/main/sdxl_models/ip-adapter-plus_sdxl_vit-h.safetensors" \
  "$C/models/ipadapter/ip-adapter-plus_sdxl_vit-h.safetensors" 847000000
fetch "https://huggingface.co/h94/IP-Adapter/resolve/main/models/ip-adapter_sd15.safetensors" \
  "$C/models/ipadapter/ip-adapter_sd15.safetensors" 44000000
fetch "https://huggingface.co/h94/IP-Adapter-FaceID/resolve/main/ip-adapter-faceid-plusv2_sd15.bin" \
  "$C/models/ipadapter/ip-adapter-faceid-plusv2_sd15.bin" 156000000
fetch "https://huggingface.co/h94/IP-Adapter-FaceID/resolve/main/ip-adapter-faceid-plusv2_sd15_lora.safetensors" \
  "$C/models/loras/ip-adapter-faceid-plusv2_sd15_lora.safetensors" 51000000
# OpenPose controlnet for SD1.5 (pose control for outfit changes).
fetch "https://huggingface.co/lllyasviel/ControlNet-v1-1/resolve/main/control_v11p_sd15_openpose.pth" \
  "$C/models/controlnet/control_v11p_sd15_openpose.pth" 1400000000

echo "==> [4/4] ready-to-open workflows"
mkdir -p "$C/user/default/workflows"
ROOT="$ROOT" "$PY" - <<'PY'
import os, json, pathlib
root = pathlib.Path(os.environ["ROOT"])
src = root / "ComfyUI/custom_nodes/ComfyUI_InstantID/examples"
dst = root / "ComfyUI/user/default/workflows"
for name in ["InstantID_IPAdapter.json", "InstantID_basic.json",
             "InstantID_posed.json", "InstantID_depth.json"]:
    p = src / name
    if not p.is_file():
        continue
    d = json.loads(p.read_text())
    for n in d.get("nodes", []):
        w = n.get("widgets_values")
        if not isinstance(w, list):
            continue
        if n["type"] == "CheckpointLoaderSimple":
            w[0] = "sd_xl_base_1.0.safetensors"
        if n["type"] == "EmptyLatentImage":
            w[0], w[1], w[2] = 1016, 1016, 1
        if n["type"] == "KSampler":
            w[2], w[3] = 30, 4.5
    (dst / name).write_text(json.dumps(d, indent=2))
    print("  workflow:", name)
PY

echo "==> [5/5] verify"
ROOT="$ROOT" "$PY" - <<'PY'
import os
root = os.path.join(os.environ["ROOT"], "ComfyUI/models")
checks = [
    "checkpoints/sd_xl_base_1.0.safetensors",
    "instantid/ip-adapter.bin",
    "controlnet/instantid/diffusion_pytorch_model.safetensors",
    "insightface/models/antelopev2/glintr100.onnx",
    "clip_vision/CLIP-ViT-H-14-laion2B-s32B-b79K.safetensors",
    "ipadapter/ip-adapter_sdxl_vit-h.safetensors",
    "ipadapter/ip-adapter-plus_sdxl_vit-h.safetensors",
]
for rel in checks:
    p = os.path.join(root, rel)
    ok = os.path.isfile(p) and os.path.getsize(p) > 1024
    print(("  OK   " if ok else "  MISS ") + rel)
PY
echo "==> done. Restart ComfyUI to load the new nodes."
