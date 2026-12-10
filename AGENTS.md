# AGENTS.md

## स्थायी नियम (Permanent rule — always follow)

जब भी यूज़र इस सर्वर पर कोई नया skill, tool, python/npm/apt पैकेज या AI मॉडल इंस्टॉल करवाए, तो काम पूरा होते ही तुरंत `setup.sh`, `requirements.txt` और `skills/` फ़ोल्डर को अपडेट करो। इसके बाद बड़ी वीडियो फ़ाइलों (`*.mp4`, `*.zip`) को छोड़कर बाकी सभी बदलावों को सीधे GitHub रिपॉजिटरी (`Munna93s/opencode-server`) में push कर दो।

### Image input — "Cannot read image" permanent fix (HARD RULE)

Jab bhi user image bheje aur model/harness `Cannot read image (this model does not support image input)` de, ya image dikh na rahi ho, **kabhi user ko "I can't see images" bolkar rukna nahi hai**. Ye model capability limit hai, image lost nahi hoti. Hamesha ye recovery flow chalayein:

```bash
# 1) Session history se inline image attachments disk par nikaalo
python3 scripts/extract-session-images.py --all

# 2) Auto-described result dekho (auto-vision watcher LAST_SEEN.md likhta hai)
cat ~/image-inbox/LAST_SEEN.md | tail -120

# 3) Agar description nahi mila, newest image ko directly describe karo
see
# ya specific sawal ke saath:
bash skills/image-vision/vision.sh "$(ls -t ~/image-inbox/attachment_* /tmp/opencode/inbox/* 2>/dev/null | head -1)" "Describe this image in detail."
```

Agar disk par koi image file na mile, to user ko browser upload page use karne ko bolo: `http://localhost:8388/` (script: `skills/image-vision/upload_server.py`, alias `image-upload`). Upload ke baad `cat /tmp/opencode/vision_latest.txt` se path lo aur `vision.sh`/`see` se describe karo.

Permanent infra: `scripts/image-attachment-watch.sh` session images ko `~/image-inbox/` me extract karta hai; `skills/image-vision/auto-vision-watch.sh` unhe describe karke `~/image-inbox/LAST_SEEN.md` me likhta hai; `scripts/opencode-watchdog.sh` in watchers ko alive rakhta hai. `setup.sh` inhe install/start karta hai. Image/media files GitHub par upload nahi karni.

English: On any `Cannot read image (this model does not support image input)` or missing-image case, never stop at "I can't see images". Extract session attachments with `python3 scripts/extract-session-images.py --all`, read `~/image-inbox/LAST_SEEN.md`, or run `see`/`vision.sh` on the newest extracted image. If no file exists, use the local upload page at `http://localhost:8388/` and then describe the uploaded path. The attachment bridge + auto-vision watchers + watchdog keep this working permanently; do not upload images to GitHub.

### "Run stopped with an error" / sudden stop — permanent fix (HARD RULE)

Agar OpenCode run beech me `Run stopped with an error`, `EACCES ... service.json`, ya achanak stop ho jaye, to ye usually runtime/config/permission issue hota hai, normal chat error nahi. Turant ye recovery karo:

```bash
# 1) Runtime guard (permissions + config + watchers + watchdog)
bash scripts/ensure-opencode-runtime.sh

# 2) Agar ~/.config/opencode root-owned ho gaya ho to fix karo
sudo chown -R runner:runner ~/.config/opencode ~/.local/share/opencode 2>/dev/null || true
chmod -R u+rwX ~/.config/opencode ~/.local/share/opencode 2>/dev/null || true

# 3) Watchdog/status check
pgrep -af 'opencode serve|opencode-watchdog|cloudflared tunnel' || true
tail -n 60 /tmp/opencode/watchdog.log 2>/dev/null || true
tail -n 80 /tmp/opencode.log 2>/dev/null || true
```

Permanent infra: `setup.sh` ab essential bootstrap hamesha karta hai (exit-before-heavy-restore bug removed), `scripts/ensure-opencode-runtime.sh` idempotent guard hai, `scripts/opencode-watchdog.sh` server/tunnel/image-watchers ko auto-restart + OOM-protect karta hai, aur GitHub workflow server start se pehle `.config/opencode` ownership fix karta hai. Kisi bhi normal task ke liye in watchdog/control-plane processes ko kill mat karo.

English: For sudden `Run stopped with an error` / service.json EACCES / unexpected stop, run `scripts/ensure-opencode-runtime.sh`, fix `~/.config/opencode` ownership if needed, and verify watchdog/server logs. The permanent fix is in setup bootstrap + runtime guard + watchdog + workflow ownership repair; do not kill control-plane processes during normal work.

### ComfyUI — hamesha safe wrapper (HARD RULE)

ComfyUI se related har kaam me **sirf** `scripts/comfyui_safe.sh` (alias: `comfyui`) use karo. Seedha `nohup ./ComfyUI/venv/bin/python ./ComfyUI/main.py ...`, bare `python main.py`, ya cleanup ke liye `pkill -f comfy` / `killall python` **kabhi mat karo**. Is VM par OpenCode server, Cloudflare tunnel aur GitHub runner ek hi session me chalte hain — seedha launch ya broad kill se poora control plane (aur GitHub link) band ho jata hai.

```bash
scripts/comfyui_safe.sh start     # ya: comfyui start
scripts/comfyui_safe.sh status    # comfyui status
scripts/comfyui_safe.sh stop      # comfyui stop — sirf apna recorded PID group kill karta hai
# SDXL/InstantID ke liye: COMFYUI_MIN_FREE_GIB=12 scripts/comfyui_safe.sh start
# CPU threads badalne ke liye: COMFYUI_THREADS=4 scripts/comfyui_safe.sh start
```

Har naye session me yehi rule follow karo, chahe user "ComfyUI chalao", "image generate karo", "workflow run karo" ya "server theek karo" bole. Naya custom launch command mat banayein — wrapper hi use karna hai. Detail: `skills/comfyui/SKILL.md`.

English: Always launch ComfyUI through `scripts/comfyui_safe.sh` (alias `comfyui`). Never use a bare `nohup .../main.py` or name-based `pkill`. The wrapper detaches it into its own session, caps CPU threads, gates on free RAM and sets `oom_score_adj=800`, so heavy CPU inference cannot take down the GitHub-hosted OpenCode server/tunnel. The control-plane processes are OOM-protected (`-1000`) by `scripts/opencode-watchdog.sh`.

### GitHub par media kabhi upload mat karein (HARD RULE)

GitHub storage kam hai. **Koi bhi video, photo, audio ya clip** (`.mp4`, `.mov`, `.zip`, `.jpg`, `.png`, `.mp3`, `.wav` etc.) repo, release, release asset, GitHub LFS, gist ya kisi bhi GitHub-backed jagah par push/upload mat karein. Ye files hamesha local (`.gitignore` wali jagah) ya `/tmp/opencode` me rakhein. Sirf text manifests (`.txt`, `.md`, `.json`, `.srt`), scripts aur code GitHub par ja sakte hain.

Agar user ko download link chahiye, to **hamesha local file server + Cloudflare quick tunnel** se dena. Format exactly aisa hota hai: `https://<name>.trycloudflare.com/<filename>` (example: `https://psychology-radios-genes-academic.trycloudflare.com/black_porsche_clean_pro_v2.mp4`). Clips ke liye setup already chal raha hai:

```bash
python3 -m http.server 8390 --bind 127.0.0.1 --directory /home/runner/work/opencode-server/opencode-server/clips
cloudflared tunnel --url http://127.0.0.1:8390 > /tmp/opencode/drift_share_tunnel.log 2>&1 &
```

Tunnel URL `/tmp/opencode/drift_share_url.txt` me save hota hai; link dene se pehle usse padhein aur `curl -I` se verify karein. GitHub release asset, tmpfiles.org ya koi external file host **kabhi** use mat karein. Quick-tunnel URL restart par badal sakta hai — purana URL hardcode mat karein.

### English (same rule)

GitHub storage is limited. **Never upload any video, photo, audio or clip** to the repository, a release, a release asset, LFS, a gist, or anywhere GitHub-backed. Keep those files local / in `/tmp/opencode`. Only text manifests (`.txt`, `.md`, `.json`, `.srt`), scripts and code may be pushed. Download links must always be served from a local file server through a Cloudflare quick tunnel, in the form `https://<name>.trycloudflare.com/<filename>`. Reuse the running tunnel on port 8390 (URL in `/tmp/opencode/drift_share_url.txt`) and verify with `curl -I` before sharing. Never use GitHub release assets or external file hosts for links; quick-tunnel URLs can change after a restart, so read the current URL instead of hardcoding it.

### English (same rule, for reference)

Whenever the user installs any new skill, tool, Python/npm/apt package, or AI model on this server, immediately update `setup.sh`, `requirements.txt`, and the `skills/` folder as soon as the work is done. Then push every change except large video files (`*.mp4`, `*.zip`) directly to the GitHub repository `Munna93s/opencode-server`.

### Kam shuru karne se pehle check (Pre-check rule — hamesha follow karein)

Jab bhi user koi naya kam bataye (`jo kam karna hai`), toh sabse pehle ye check karein:

1. `./scripts/kaam.sh "<user ka kam>"` chalayein (ya `~/.local/bin/kaam "<kam>"`). Ye installed skills (`skills/` folder), CLI tools (ffmpeg, yt-dlp, tesseract, ollama, opencode, igos, ocr, image-upload, see), pip packages, aur AI models (Ollama + OpenCode default model) ki list nikalega.
2. User ke kam se related installed skill / tool / AI select karein (script ki "SIFARISH" section mein dekhein).
3. Usi installed skill / tool / AI ka use karke kam shuru karein.
4. Agar koi zaroori skill / tool / AI install nahi hai, toh user se poochein — phir `setup.sh`, `requirements.txt` aur `skills/` update karke install karwayein, aur badlaav GitHub (`Munna93s/opencode-server`) par push karein.

Yeh rule har baar kaam shuru karne se pehle lagu hogi taaki pehle check karein, phir related install cheezon ka use karein.

### English (same rule, for reference)

Before starting any user task, always run `./scripts/kaam.sh "<task>"` (or `~/.local/bin/kaam "<task>"`). It inventories installed skills (`skills/`), CLI tools, pip packages, and AI models (Ollama + OpenCode default). Then pick the related installed skill/tool/AI from the "SIFARISH" section and use it to start the work. If something needed isn't installed, ask the user, then update `setup.sh`, `requirements.txt`, and `skills/`, install it, and push to GitHub (`Munna93s/opencode-server`).

## Supporting notes

- Default OpenCode model is `opencode/big-pickle` (free, reliable tool use with all skills + this AGENTS.md). Local Ollama models (`qwen2.5:7b`, etc.) are opt-in via the `unlimited` command or `/model` in the TUI — they are offline fallbacks only, because small 7B models loop on the tool-call protocol when 82 skills are loaded. Do not set a local 7B model as the default again.
- Git push authentication is configured automatically on server start by `.github/workflows/server.yml` using the repository's `GH_PAT` secret. Do not ask the user for a token unless that secret is missing or invalid.
- Large binaries are listed in `.gitignore` and stay local only; captions, SRT, JSON and text manifests are backed up.
- After any install, run `bash -n setup.sh` and validate `.github/workflows/server.yml` before committing.

## Modal GPU offloading (on-demand only)

When the user explicitly asks for a GPU-heavy job (ComfyUI render, FaceFusion
swap, or general GPU inference), use `modal_gpu.py` instead of trying to run it
on this CPU-only VM. Never run Modal automatically on push, server start, or as
part of any other task — only on an explicit request. Local CPU tools and the
`comfyui_safe.sh` rule above still apply to local work.

- From the repo root, with `MODAL_TOKEN_ID` and `MODAL_TOKEN_SECRET` exported in
  the terminal (or written to `~/.modal.toml` by `modal setup`):

  ```bash
  modal run modal_gpu.py --task comfyui --args '{"workflow":"workflow.json"}'
  modal run modal_gpu.py --task facefusion --args '{"source":"face.jpg","target":"target.mp4"}'
  modal run modal_gpu.py --task general --args '{"command":"python -c \"import torch; print(torch.cuda.get_device_name(0))\" "}'
  ```

- Inputs go in `gpu_inputs/` (override with `--input-dir`); generated files are
  downloaded into `output/` (override with `--output-dir`). Use `--upload-models`
  only when the user accepts a large upload of local `ComfyUI/models`.
- Every function in `modal_gpu.py` requests `gpu="T4"`. Dependencies are installed
  inside the Modal image from `requirements-comfyui.txt` /
  `requirements-facefusion.txt`, never into this server's system Python.
- GitHub path: dispatch only `.github/workflows/modal-gpu.yml` via
  `workflow_dispatch` with the `MODAL_TOKEN_ID` / `MODAL_TOKEN_SECRET` secrets.
  That workflow commits text manifests/logs from `output/`; media files remain
  gitignored and local, per the hard rule above.
- The Modal CLI is installed with `python3 -m pip install --user modal`. Existing
  `setup.sh`, `requirements.txt`, `server.yml` and CPU-only configs are left
  untouched on purpose; do not add Modal to startup automation.

## Dastan series (India history shorts) — read before any Dastan work

Before starting, writing, voicing, or rendering anything for the Dastan series,
read both files and follow them:

- `docs/dastan-ep1-memory.md` — permanent format rules (9:16 reel style, Hinglish VO,
  sample-before-render, footage preview, no media on the repo).
- `docs/dastan-growth-research.md` — permanent niche research (proven topics + view
  proof, winning title/duration pattern, earning math, EP1/EP2 decisions, part plans).
  Do not re-run this research each session; update the file instead.
