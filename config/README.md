# OpenCode auto-fallback backup

- `opencode.json` — sanitized global OpenCode config. Keys are referenced as
  `{env:GEMINI_API_KEY}` and `{env:GROQ_API_KEY}`; no secrets are stored here.
- `rate-limit-fallback.json` — chain config: free OpenCode model → Gemini →
  Groq on 429/rate-limit errors, with a 3600 s cooldown and cycle-back.
- `server.yml` — the intended updated `.github/workflows/server.yml`. It adds
  the step that restores the config and loads the keys from GitHub Secrets
  into `~/.config/opencode/.env.local` on every server start.

  The server's GitHub App token cannot modify workflow files, so this file is
  kept here as the backup. With a token that has `workflows` permission, copy
  it to `.github/workflows/server.yml` and push.

## byNara router (optional, paid)

`bynara/gpt-5.6-luna` and `bynara/gpt-6-luna` are declared in `opencode.json`
as an OpenAI-compatible custom provider pointing at `https://router.bynara.id/v1`.
It is opt-in via `/model`; the default stays `opencode/big-pickle`.

Set the key locally (never in the repository):

```bash
bash scripts/set-bynara-key.sh     # hidden prompt, writes ~/.config/opencode/.env.local (0600)
opencode service restart           # only needed to load a newly added env var
opencode models | grep bynara      # confirm the provider is visible
```

The script reads the key with `read -rs`, so it is not echoed or stored in
shell history. `BYNARA_API_KEY` can also be supplied as a GitHub Secret and
exported to the server process the same way as the keys below.

## Required GitHub Secrets (repo Settings → Secrets and variables → Actions)

- `GEMINI_API_KEY` — Google Gemini API key.
- `GROQ_API_KEY` — Groq API key.

Both are exported by the workflow to the OpenCode server process; the values
are never written to the repository.
