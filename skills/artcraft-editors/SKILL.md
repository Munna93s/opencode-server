---
name: artcraft-editors
description: Edit video, motion graphics and photos on this headless server with the ArtCraft CLI tools (filmcraft-cli, effectcraft-cli, photocraft-cli). Use for reel editing — import, cut, trim, caption tracks, colour, audio mix, 9:16 export — or for thumbnails, motion-graphic intros and batch image work, with no GUI and no API key.
---

# ArtCraft editors (headless)

Three pure-Rust editors from the same team, installed as headless CLIs by
`scripts/artcraft.sh` (also run by `setup.sh`; `ARTCRAFT_INSTALL=0` skips it).
No display, no API key, no model cost. Everything is CPU rendering.

| Binary | Job |
|---|---|
| `filmcraft-cli` | Nonlinear video editor: cut, trim, slip/slide, transitions, Lumetri colour, audio mixer, caption tracks, text/shape graphics, export |
| `effectcraft-cli` | Motion graphics and compositing: 766 commands, 308 effects, keyframes, templates |
| `photocraft-cli` | Photo editor: layers, masks, adjustment layers, PSD read/write, batch actions |

Check install: `scripts/artcraft.sh status` · reinstall: `scripts/artcraft.sh install`

## Which tool for which job

Both stay installed. This skill is for **editing and rendering** what already
exists. For **authoring a new composition** from scratch (scene per beat,
semantic layout, SVML/SVS, reference-video structure cloning, browser capture),
use the `hypit` skill instead — it is the composing engine, not an editor.
Rule of thumb: `hypit` decides what the reel *is*; `filmcraft-cli` cuts,
captions, grades and exports it; `effectcraft-cli` builds comps like lower
thirds; `photocraft-cli` makes the cover. Full table:
`templates/video-toolchain.md`.

## FilmCraft: the reel pipeline

Every action is a command; `filmcraft-cli commands --json` lists all of them and
`describe <id>` gives exact params. Times accept `ticks`, `frame`, `seconds` or
`timecode`.

```bash
# 1) new project + import media (creates the .fcproj)
filmcraft-cli --save-as reel.fcproj import clip1.mp4 clip2.mp4

# 2) vertical sequence, 1080x1920 @30fps
filmcraft-cli --project reel.fcproj --save exec file.newSequence \
  '{"name":"Reel","width":1080,"height":1920,"fps":30}'

# 3) put clips on V1 back to back
filmcraft-cli --project reel.fcproj --save exec timeline.place \
  '{"items":[1,2],"track":"V1","seconds":0}'

# 4) edits: razor / trim / ripple delete at a beat
filmcraft-cli --project reel.fcproj --save exec timeline.razor '{"seconds":2.5}'
filmcraft-cli --project reel.fcproj --save exec timeline.delete

# 5) burned-in captions (native caption track, styled)
filmcraft-cli --project reel.fcproj --save exec captions.newTrack \
  '{"format":"Subtitle","name":"Reels"}'
filmcraft-cli --project reel.fcproj --save exec captions.add \
  '{"track":"C1","text":"Pehli line","seconds":0,"durationSeconds":1.5}'
filmcraft-cli --project reel.fcproj --save exec captions.setStyle \
  '{"track":"C1","size":64,"color":"#ffffff","background":true,"backgroundColor":"#000000cc","align":"center","anchor":"bottom","margin":0.18,"fontStyle":"Bold"}'

# 6) export / proof frame
filmcraft-cli --project reel.fcproj export out.mp4 --format h264 --quality 80
filmcraft-cli --project reel.fcproj render --seconds 0.8 --out frame.png
```

Other useful ids: `timeline.trim`, `timeline.roll`, `timeline.slip`,
`timeline.slide`, `timeline.rateStretch`, `lumetri.setLook`,
`lumetri.applyPreset`, `edit.rippleDelete`, `captions.setTimes`,
`captions.split`, `file.newColorMatte`, `file.newSequenceFromClip`.
`--demo` opens the built-in demo project (good for a quick smoke test).

## EffectCraft

```bash
effectcraft-cli info                                  # project + active comp
effectcraft-cli render --comp Main --out out.mp4 --start 0 --end 3 --fps 30
effectcraft-cli render-frame --comp Main --time 1 --out frame.png
effectcraft-cli set Main '#1' transform/position '[100,360]' --time 0 main.ecproj --save
effectcraft-cli run --commands steps.json             # batch of commands
```

## PhotoCraft

```bash
photocraft-cli info image.png
photocraft-cli convert in.psd out.png
photocraft-cli run image.png --actions actions.json --out edited.png
photocraft-cli batch --actions grade.json --in ./raw --out ./graded
```

## MCP (optional)

All three expose `*-cli mcp` (stdio). Add one to `~/.config/opencode/opencode.json`
under `mcp` only if a task really needs tool-style calls; scripting the CLI
directly is usually simpler and cheaper.

## Gotchas found on this server

- The **GUI** binaries do not run here (no display). Only use the `*-cli` ones.
- `timeline.place` needs the item id from `inspect project`, not a file path.
- `--save` is required on every `exec` call, otherwise the edit is discarded.
- Exports are software-encoded H.264; roughly 14–23 fps at 1080x1920 on this VM.
- Verify a frame with `skills/image-vision/vision.sh frame.png "..."` when the
  result matters — cheaper than re-rendering blindly.
