# opencode-server

OpenCode cloud server: skills, tools, scripts and local media apps.

## Hindi Dubber (free video dubbing)

`app/` is a free, local web app that takes a video in **any language** and
renders a **Hindi-dubbed** MP4 (speaker-wise voices, background music kept).

```bash
bash scripts/install_dubbing.sh --with-models   # one-time, ~5 GB
hindi-dub start --tunnel                        # http://127.0.0.1:8410
```

See [docs/hindi-dubber.md](docs/hindi-dubber.md) and
[skills/hindi-dubber/SKILL.md](skills/hindi-dubber/SKILL.md).
