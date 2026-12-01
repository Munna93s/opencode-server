---
name: local-uncensored-chat
description: Use the locally installed FastChat-style web UI for Ollama models on this server (bundled from the user-supplied USB-Uncensored-LLM kit). Covers starting/stopping the UI on localhost:3333, the imported gemma2-2b-local model, and the safety limits. Use when the user asks to open/chat with the local model web UI, start the local chat, or check which local models are available.
---

# Local chat UI (from USB-Uncensored-LLM kit)

Installed 2026-12-01 from a user-supplied zip of the (deprecated)
`USB-Uncensored-LLM` repository. The upstream project is a portable Ollama +
web-chat bundle; on this VM only the pieces that do not disturb the existing
control plane were installed.

## What is actually installed

- UI source (text only): `tools/local-uncensored-chat/` — `chat_server.py`
  (patched to bind `127.0.0.1`, not `0.0.0.0`) and `FastChatUI.html`.
  The UI has **no authentication** — never expose port 3333 publicly.
- Launcher: `scripts/start-local-chat.sh {start|stop|status}`.
- Model: `gemma2-2b-local` in the existing Ollama store (GGUF from
  `bartowski/gemma-2-2b-it-abliterated-GGUF`, ~1.7 GB). The original repo's
  jailbreak system prompt was replaced with a neutral one. Source GGUF and
  Modelfile stay local under `/tmp/opencode/USB-Uncensored-LLM/` — never commit
  model binaries to GitHub.
- Ollama itself is **not** reinstalled: it already runs on `127.0.0.1:11434`
  with the server's other models. The upstream `Linux/install.sh` was intentionally
  not run — it downloads a second Ollama runtime, uses `pkill -f ollama-linux`,
  and would conflict on port 11434.

## Usage

```bash
scripts/start-local-chat.sh start     # http://127.0.0.1:3333
scripts/start-local-chat.sh status
scripts/start-local-chat.sh stop
ollama list                            # shows gemma2-2b-local and the other models
```

The UI proxies `/api/chat` and `/api/generate` to Ollama at `127.0.0.1:11434`.
Chats auto-save under `tools/local-uncensored-chat/chat_data/` (gitignored by the
launcher's runtime writes; do not commit conversation logs).

## Limits

- 4 vCPU / 15 GB RAM: a 2B model is usable for plain chat but slow; 9B/12B models
  in the upstream catalog are impractical here.
- This 2B model is *not* suitable as an OpenCode agent model: small models loop on
  the tool-call protocol with 147 skills loaded. Use it via the web UI instead of
  `/model`.
- The model weights are an "abliterated" fine-tune. Do not use it for harmful
  content; the assistant's neutral system prompt is deliberate.
