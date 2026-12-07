# Source / attribution: ArtCraft headless editors (FilmCraft, EffectCraft, PhotoCraft)

- FilmCraft: <https://github.com/storytold/filmcraft> (MIT OR Apache-2.0)
- EffectCraft: <https://github.com/storytold/effectcraft> (MIT OR Apache-2.0)
- PhotoCraft: <https://github.com/storytold/photocraft> (MIT OR Apache-2.0)
- Same team as **Craft Anything** (see `craft-anything-review.md`), reviewed
  2026-12-07. All three are pure-Rust desktop apps that also ship a **headless
  CLI with the full engine**, which is what this server installs.

## What is installed

`scripts/artcraft.sh install` downloads only the `*-cli` binary out of each
official GitHub release tarball and links it into `~/.local/bin`:

| Binary | Version pinned | Download | Verified here |
|---|---|---|---|
| `filmcraft-cli` | 0.21.1 | ~92 MB | 748 commands, H.264 1080x1920 export |
| `effectcraft-cli` | 0.26.0 | ~114 MB | 766 commands / 308 effects, 1920x1080 H.264 |
| `photocraft-cli` | 0.24.2 | ~126 MB | PNG info/convert, batch, PSD support |

The GUI binaries (132 / 123 / 283 MB) are deliberately **not** installed — there
is no display on this server. Binaries live in `~/.local/opt/artcraft/` and are
never committed to the repo.

## Verified on 2026-12-07 (CPU-only VM)

```
filmcraft-cli --demo render --seconds 1 --scale 0.5   → 960x540 PNG in 50 ms
filmcraft-cli --demo export … --format h264           → 72 frames in 3.1 s (23 fps)
import 4 s clip → 1080x1920 @30 sequence → export     → 120 frames in 8.6 s (14 fps)
caption track + styled caption                        → rendered into the PNG (checked with image-vision)
effectcraft-cli render --start 0 --end 2 --fps 30     → 60 frames 1920x1080 in 4.2 s
photocraft-cli info demo.png                          → JSON document/layer tree
```

All headless, offline, no API key, no model charges.

## Why this matters for the reel workflow

- FilmCraft gives cuts, trims, ripple/roll/slip/slide, speed changes, 26 blend
  modes, Lumetri-style colour, a real audio mixer with keyframed effects,
  **native caption tracks** (Subtitle/CEA-608/CEA-708) with styling, and
  text/shape/pen graphics — all scriptable.
- EffectCraft covers motion-graphic intros, lower thirds and VFX.
- PhotoCraft covers thumbnails, covers and batch grading, and reads/writes PSD.

Each also has an MCP server (`*-cli mcp`) and a JSON control channel, so an
agent can drive exactly the same engine the GUI uses.

## Safety / honesty notes

- Licence is MIT OR Apache-2.0 for the code; bundled fonts, icons and assets
  keep their own licences (each repo lists them).
- Brand assets are trademarks and must not be reused in forks.
- These are **editors**, not generators: they do not create footage, voices or
  images. Pair with footage you own; no AI model is involved.
- Crash risk on alpha-stage software: keep projects small, save often, and
  export intermediates for long timelines.

## Repo wiring

- `scripts/artcraft.sh` — install / status / uninstall (pinned versions).
- `setup.sh` — runs the install at boot unless `ARTCRAFT_INSTALL=0`.
- `skills/artcraft-editors/SKILL.md` — how an agent should drive the three CLIs.
- No pip packages and no npm packages are required.
