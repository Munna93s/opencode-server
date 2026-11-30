# AGENTS.md

## स्थायी नियम (Permanent rule — always follow)

जब भी यूज़र इस सर्वर पर कोई नया skill, tool, python/npm/apt पैकेज या AI मॉडल इंस्टॉल करवाए, तो काम पूरा होते ही तुरंत `setup.sh`, `requirements.txt` और `skills/` फ़ोल्डर को अपडेट करो। इसके बाद बड़ी वीडियो फ़ाइलों (`*.mp4`, `*.zip`) को छोड़कर बाकी सभी बदलावों को सीधे GitHub रिपॉजिटरी (`Munna93s/opencode-server`) में push कर दो।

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
