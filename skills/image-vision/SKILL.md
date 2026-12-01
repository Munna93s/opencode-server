---
name: image-vision
description: Image input support for any model. Use this whenever you need to actually SEE an image - screenshots, frame grids, video QA strips, memes, diagrams, charts, UI mockups - and the current model says "this model does not support image input" or "Cannot read image". Delegates to the free OpenCode vision-language model opencode/nemotron-3.5-super-vl-free via `vision.sh <path> [question]`, which attaches the image with `opencode run --file`. Also ships a browser upload server (`upload_server.py`) for when chat attachments never reach the server disk, plus an auto-watch inbox (`~/image-inbox`) with a `see` command that describes dropped images into `~/image-inbox/LAST_SEEN.md`. No API key needed. Also useful as a general second opinion on images.
---

# Image Vision (see images from any model)

The current model may be text-only: its `read` tool returns "Image read successfully"
followed by "this model does not support image input". That is a model capability
limit, not a broken image. Use this skill instead.

## How to use

From this skill's base directory:

```bash
bash vision.sh /path/to/image.jpg "Describe what you see and where the facecam is"
```

- First argument: image path (png/jpg/webp/gif).
- Remaining arguments: the question, free form.
- Optional env `VISION_MODEL=provider/model` to override the cloud default
  (`opencode/nemotron-3.5-super-vl-free`, free).
- Optional env `VISION_LOCAL_ONLY=1` to skip the cloud model entirely and use
  local Ollama vision. `VISION_LOCAL_MODEL` overrides the local model
  (default `qwen2.5vl:3b`).

`vision.sh` first tries `opencode run --model <vision-model> --file <image>
<question>`. If the cloud free tier is exhausted (`Free usage limit reached`,
`Permission denied on the service`), it **automatically falls back to local
Ollama** via the REST API, so vision is never permanently blocked. The local
model is installed by `setup.sh` (official Ollama + `qwen2.5vl:3b`) and has no
rate limit. It is slower on CPU, so use it for identification/OCR, not long
video-QA batches.

## When the image never arrives on disk

If a chat attachment produces "Cannot read image" and no new image file exists on
the server, use the built-in browser uploader:

```bash
python3 skills/image-vision/upload_server.py          # or: image-upload
# open http://localhost:8388/ in a browser, pick the image, click Upload
cat /tmp/opencode/vision_latest.txt                    # path of the last upload
bash vision.sh "$(cat /tmp/opencode/vision_latest.txt)" "Describe the image"
```

Env: `VISION_UPLOAD_PORT` (default 8388), `VISION_UPLOAD_DIR` (default
`/tmp/opencode/vision_uploads`). Stdlib only, no new packages. Setup.sh starts it
with `VISION_UPLOAD_DIR=/tmp/opencode/inbox`, so every browser upload is picked up
by `auto-vision-watch.sh` and described into `~/image-inbox/LAST_SEEN.md`
automatically. Run it manually in the background if it is not listening.

## Automatic "user sent an image in chat" workflow

Chat attachments are handed straight to the active model. If that model is
text-only, the harness replies `Cannot read image (this model does not support
image input)`. **The image is not lost**: OpenCode still keeps it as an inline
base64 part under `files` in the session message history (API:
`/api/session/<id>/message`). Setup.sh installs a permanent bridge:

- `image-attach` (`scripts/extract-session-images.py`, symlink in
  `~/.local/bin`): pulls inline image parts out of any session into
  `~/image-inbox/attachment_<sha12>.jpg`. Use `--session <id>` or `--all`.
- `scripts/image-attachment-watch.sh`: background watcher that runs
  `image-attach --all` every 15s. Combined with `auto-vision-watch.sh`, each
  image is described into `~/image-inbox/LAST_SEEN.md` automatically.
- `see` (symlink at `~/.local/bin/see`, script `see.sh`): prints a description of
  a given image path, or of the newest image found in `~/image-inbox`,
  `/tmp/opencode/inbox`, `~/Downloads` or `~/Pictures` (which includes the
  browser uploader's `VISION_UPLOAD_DIR` if configured to `/tmp/opencode/inbox`).
- `auto-vision-watch.sh`: a background watcher started by setup.sh. It notices
  new images in those folders, runs the VL model on them and appends the result
  to `~/image-inbox/LAST_SEEN.md`.

Agent procedure when the user says they sent an image (or you see the
`Cannot read image` error):

1. Run `image-recover` (alias: `cannot-read-image-fix`) — it extracts session
   attachments, prints `~/image-inbox/LAST_SEEN.md` if present, or describes the
   newest extracted image via `vision.sh`.
2. Manual fallback: `python3 scripts/extract-session-images.py --all` then
   `cat ~/image-inbox/LAST_SEEN.md`, or `see` / `bash vision.sh <path> "<question>"`.
3. If no file exists at all, open `http://localhost:8388/` (browser upload server,
   alias `image-upload`) or ask the user to save the image into `~/image-inbox`.
4. Never answer "I can't see images" without trying these steps first. The bridge
   is permanent: watchdog restarts attachment/vision watchers and upload server.

## Good prompts

- "Describe this image in detail. List all visible text/UI. If a streamer facecam
  overlay is visible, give its exact position as fractions x,y,w,h of the frame
  (origin top-left)."  ← best for clip framing / ortha-clipper `--cam`
- "Read every word in this screenshot and report it verbatim."
- "What is wrong with this UI? List concrete issues with positions."
- "Does this QA strip show burned-in captions and a hook box? Any clipping or
  overflow?"

## Notes

- The VL model bills to the OpenCode free tier; no API key or extra install needed.
- Default path when installed: `skills/image-vision/vision.sh` in the repo, copied
  to `~/.config/opencode/skill/image-vision/` by setup.sh (along with `see.sh`,
  `auto-vision-watch.sh` and `upload_server.py`).
- Watcher logs: `/tmp/opencode/image-vision-watch.log`; processed-image state:
  `/tmp/opencode/image-vision-seen.tsv`. Delete the state file to force a re-scan.
- Attachment bridge log: `/tmp/opencode/image-attachment-watch.log`; state:
  `/tmp/opencode/extracted-session-images.tsv` (one sha256 per saved image).
- `~/.config/opencode/opencode.json` keeps `model = "opencode/big-pickle"` as the
  default for reliable tool use. Chat images reach disk through the attachment
  bridge above, so a text-only default does not block vision. A vision-native
  session can still be started with `/model opencode/nemotron-3.5-super-vl-free`.
  Existing sessions keep their
  original model — start a new session, or use the upload/inbox helpers.
- For videos, extract a frame first (`ffmpeg -ss 10 -i video.mp4 -frames:v 1 out.jpg`)
  or use the `sheet.jpg` / `*_qa.jpg` that ortha-clipper already produces.
