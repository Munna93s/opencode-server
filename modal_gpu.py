"""On-demand GPU offloading for this repo through Modal (default GPU: T4).

IMPORTANT: nothing here runs automatically. A GPU container is started only when
you explicitly run `modal run modal_gpu.py ...` from this terminal, or dispatch
the manual `.github/workflows/modal-gpu.yml` workflow. No push/server-start hook
calls this file.

Run from the repository root (the requirements files are read at image build
time relative to the current directory):

    # ComfyUI: workflow JSON must be API-format and live in ./gpu_inputs/
    modal run modal_gpu.py --task comfyui \
      --args '{"workflow":"workflow.json"}'

    # FaceFusion: source/target are filenames inside ./gpu_inputs/
    modal run modal_gpu.py --task facefusion \
      --args '{"source":"face.jpg","target":"target.mp4","output":"result.mp4"}'

    # Arbitrary GPU command (runs in the ComfyUI/Torch image)
    modal run modal_gpu.py --task general \
      --args '{"command":"python -c \"import torch; print(torch.cuda.get_device_name(0))\" "}'

Optional flags: --input-dir gpu_inputs  (default: gpu_inputs),
                --output-dir output     (default: output),
                --upload-models         (uploads local ./ComfyUI/models to the
                                         persistent model volume; large!).

Modal volumes (created on first use):
    opencode-gpu-inputs   -> mounted read-only at /inputs
    opencode-gpu-outputs  -> mounted at /outputs, downloaded into ./output
    opencode-gpu-models   -> mounted read-only at /models (ComfyUI models)

Media generated in ./output stays local; it is gitignored by extension and must
not be force-added (see AGENTS.md "GitHub par media kabhi upload mat karein").
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import modal

# Default to T4; override with MODAL_GPU_TYPE only if you consciously need more
# VRAM. Every @app.function below requests a real GPU, never CPU-only execution.
GPU = os.environ.get("MODAL_GPU_TYPE", "T4")
APP_NAME = os.environ.get("MODAL_GPU_APP", "opencode-gpu")
INPUT_VOLUME = os.environ.get("MODAL_GPU_INPUT_VOLUME", "opencode-gpu-inputs")
OUTPUT_VOLUME = os.environ.get("MODAL_GPU_OUTPUT_VOLUME", "opencode-gpu-outputs")
MODEL_VOLUME = os.environ.get("MODAL_GPU_MODEL_VOLUME", "opencode-gpu-models")

app = modal.App(APP_NAME)

inputs = modal.Volume.from_name(INPUT_VOLUME, create_if_missing=True)
outputs = modal.Volume.from_name(OUTPUT_VOLUME, create_if_missing=True)
models = modal.Volume.from_name(MODEL_VOLUME, create_if_missing=True)

VOLUMES = {
    "/inputs": inputs.with_mount_options(read_only=True),
    "/outputs": outputs,
    "/models": models.with_mount_options(read_only=True),
}

# Base tooling only; heavy Python stacks are installed from this repo's own
# pinned requirement files inside the Modal container image.
base_image = modal.Image.debian_slim(python_version="3.11").apt_install(
    "git", "ffmpeg", "libgl1", "libglib2.0-0", "libsm6", "libxext6"
)

# ComfyUI: pinned deps (torch, numpy, insightface, ... ) come straight from the
# same file setup.sh uses for its isolated local venv.
comfy_image = (
    base_image.pip_install_from_requirements("requirements-comfyui.txt")
    .run_commands(
        "git clone --depth 1 https://github.com/comfyanonymous/ComfyUI.git /opt/ComfyUI"
    )
    .env({"PYTHONPATH": "/opt/ComfyUI"})
)

# FaceFusion: pinned deps from requirements-facefusion.txt. The repo pins the
# CPU onnxruntime wheel, so we swap in the GPU wheel of the SAME pinned version
# to enable the CUDA execution provider on the T4.
facefusion_image = (
    base_image.pip_install_from_requirements("requirements-facefusion.txt")
    .pip_install("onnxruntime-gpu==1.31.0")
    .run_commands(
        "git clone --depth 1 https://github.com/facefusion/facefusion.git /opt/facefusion"
    )
)

TIMEOUT = 3 * 60 * 60


def _reset_outputs() -> None:
    """Start each run with a clean output volume (keeps the volume itself)."""
    outputs.reload()
    for entry in outputs.listdir("/"):
        target = Path("/outputs") / Path(entry.path).name
        if not target.exists():
            continue
        if target.is_dir():
            shutil.rmtree(target)
        else:
            target.unlink()


def _write_manifest(task: str, payload: dict[str, Any], extra: dict[str, Any]) -> None:
    manifest = {"task": task, "args": payload, **extra}
    Path("/outputs/run_manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
    )


def _run_command(cmd: list[str], cwd: str) -> None:
    """Stream a subprocess to the Modal log and fail loudly on error."""
    print(f"$ {' '.join(cmd)}", flush=True)
    with subprocess.Popen(
        cmd,
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    ) as proc:
        assert proc.stdout is not None
        for line in proc.stdout:
            print(line.rstrip(), flush=True)
        if proc.wait() != 0:
            raise RuntimeError(f"Command failed with exit code {proc.returncode}: {cmd}")


@app.function(
    image=comfy_image,
    gpu=GPU,
    timeout=TIMEOUT,
    volumes=VOLUMES,
)
def comfyui(args: dict[str, Any] | None = None) -> dict[str, Any]:
    """Run one API-format ComfyUI workflow with --prompt on a GPU."""
    payload = dict(args or {})
    _reset_outputs()

    # ComfyUI expects a cloned models tree. Point it at the persistent volume.
    models_dir = Path("/opt/ComfyUI/models")
    if models_dir.is_dir():
        shutil.rmtree(models_dir)
    models_dir.symlink_to("/models", target_is_directory=True)

    workflow = payload.get("workflow")
    if isinstance(workflow, dict):
        workflow_path = Path("/tmp/workflow.json")
        workflow_path.write_text(json.dumps(workflow), encoding="utf-8")
    elif isinstance(workflow, str):
        workflow_path = Path("/inputs") / workflow
        if not workflow_path.is_file():
            raise FileNotFoundError(
                f"{workflow_path} not found — put the workflow in --input-dir"
            )
    else:
        raise ValueError("args.workflow must be a filename or an inline API-format dict")

    cmd = [
        sys.executable,
        "/opt/ComfyUI/main.py",
        "--prompt",
        str(workflow_path),
        "--input-directory",
        "/inputs",
        "--output-directory",
        "/outputs",
        *[str(x) for x in payload.get("extra_args", [])],
    ]
    _run_command(cmd, cwd="/opt/ComfyUI")
    _write_manifest("comfyui", payload, {"workflow": str(workflow_path)})
    outputs.commit()
    return {"task": "comfyui", "files": [e.path for e in outputs.listdir("/")]}


@app.function(
    image=facefusion_image,
    gpu=GPU,
    timeout=TIMEOUT,
    volumes=VOLUMES,
)
def facefusion(args: dict[str, Any] | None = None) -> dict[str, Any]:
    """Run FaceFusion headless (face swap / restore) on a GPU.

    Consent required: only use faces the user is allowed to edit.
    """
    payload = dict(args or {})
    _reset_outputs()

    source = Path("/inputs") / payload.get("source", "source.jpg")
    target = Path("/inputs") / payload.get("target", "target.mp4")
    for path in (source, target):
        if not path.is_file():
            raise FileNotFoundError(f"{path} not found — put it in --input-dir")

    output_name = str(payload.get("output", "facefusion_result.mp4")).lstrip("/")
    output_path = Path("/outputs") / output_name
    output_path.parent.mkdir(parents=True, exist_ok=True)

    cmd = [
        sys.executable,
        "/opt/facefusion/facefusion.py",
        "headless-run",
        "-s",
        str(source),
        "-t",
        str(target),
        "-o",
        str(output_path),
        *[str(x) for x in payload.get("options", [])],
    ]
    _run_command(cmd, cwd="/opt/facefusion")
    _write_manifest("facefusion", payload, {"output": str(output_path)})
    outputs.commit()
    return {"task": "facefusion", "files": [e.path for e in outputs.listdir("/")]}


@app.function(
    image=comfy_image,
    gpu=GPU,
    timeout=TIMEOUT,
    volumes=VOLUMES,
)
def general(args: dict[str, Any] | None = None) -> dict[str, Any]:
    """Run an arbitrary shell/Python command with GPU + pinned Torch stack."""
    payload = dict(args or {})
    _reset_outputs()

    command = payload.get("command")
    if not command:
        raise ValueError("args.command is required for the general task")

    env = os.environ.copy()
    env["PYTHONPATH"] = "/opt/ComfyUI"
    print(f"$ bash -lc {command}", flush=True)
    with subprocess.Popen(
        ["bash", "-lc", command],
        cwd="/outputs",
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    ) as proc:
        assert proc.stdout is not None
        lines = []
        for line in proc.stdout:
            print(line.rstrip(), flush=True)
            lines.append(line)
        code = proc.wait()
        Path("/outputs/stdout.log").write_text("".join(lines), encoding="utf-8")
    if code != 0:
        raise RuntimeError(f"General command failed with exit code {code}")

    _write_manifest("general", payload, {"exit_code": code})
    outputs.commit()
    return {"task": "general", "files": [e.path for e in outputs.listdir("/")]}


def _dispatch(
    task: str,
    args: str,
    input_dir: str,
    output_dir: str,
    upload_models: bool,
) -> None:
    payload = json.loads(args or "{}")
    if not isinstance(payload, dict):
        raise ValueError("--args must be a JSON object")

    local_out = Path(output_dir).resolve()
    local_out.mkdir(parents=True, exist_ok=True)

    local_inputs = Path(input_dir).resolve()
    if local_inputs.is_dir():
        with inputs.batch_upload(force=True) as batch:
            batch.put_directory(str(local_inputs), "/")

    if upload_models:
        local_models = Path("ComfyUI/models").resolve()
        if local_models.is_dir():
            with models.batch_upload(force=True) as batch:
                batch.put_directory(str(local_models), "/")
        else:
            print("WARNING: local ComfyUI/models not found; skipping model upload")

    runners = {"comfyui": comfyui, "facefusion": facefusion, "general": general}
    if task not in runners:
        raise ValueError(f"Unknown task {task!r}; choose from {sorted(runners)}")

    print(f"Starting Modal T4 GPU task: {task}")
    result = runners[task].remote(payload)

    downloaded = []
    for entry in outputs.listdir("/"):
        if entry.type != modal.types.FileEntryType.FILE:
            continue
        name = Path(entry.path).name
        if not name:
            continue
        destination = local_out / name
        with destination.open("wb") as handle:
            for chunk in outputs.read_file(entry.path):
                handle.write(chunk)
        downloaded.append(str(destination))
        print(f"Downloaded {entry.path} -> {destination} ({entry.size} bytes)")

    print(json.dumps({"result": result, "downloaded": downloaded}, indent=2))


@app.local_entrypoint()
def main(
    task: str = "comfyui",
    args: str = "{}",
    input_dir: str = "gpu_inputs",
    output_dir: str = "output",
    upload_models: bool = False,
) -> None:
    """Single dispatcher: `modal run modal_gpu.py --task ... --args '...'`."""
    _dispatch(task, args, input_dir, output_dir, upload_models)
