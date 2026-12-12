# Cinematic Skill — source & attribution

Installed: 2026-12-12
Source: https://github.com/Moh4696/cinematic-skill
Upstream example film: https://github.com/Moh4696/cinematic-skill#readme ("Twelve Seconds")
Licence: MIT · Copyright (c) 2026 exploraX
Author: exploraX (@exploraX_ on X)

## What was installed

One skill, vendored whole into `skills/cinematic-film` and restored to
`~/.config/opencode/skill/cinematic-film` by `setup.sh` on every boot.

It makes narrated films entirely from code: Skia (Python) draws every frame, so there is no
image/video model, no GPU and no API key involved. Camera moves, stamps, highlighters, counters,
maps with routes, sound effects and burned-in captions, all timed to the narrator's words.

Shipped with it: `assets/template` ("From Cherry to Cup", 25 s explainer) and
`assets/wright-flyer` ("Twelve Seconds", 90 s documentary), plus 17 scripts and 6 reference docs.

## Packages setup.sh adds

| Kind | Package | Why |
| --- | --- | --- |
| pip (user site) | `skia-python`, `numpy`, `pillow`, `scipy` | film engine, image prep, faster SFX render |
| apt | `libegl1 libgl1 libglvnd0` | `import skia` fails with `libEGL.so.1: cannot open shared object file` without them |
| apt | `espeak-ng` | free scratch voice that times the film before the final voice |
| already present | `ffmpeg` (libx264, loudnorm, sidechaincompress) | encode + mix |

No venv on purpose: the skill's docs call `python3 scripts/…` directly, so the packages go to
`~/.local/lib/python3.14/site-packages`.

## Verified on this runner (2026-12-12)

CPU-only `ubuntu-latest`, 4 vCPU / 16 GB:

1. `new_project.py` from the template, `get_fonts.py` (Bebas Neue + Homemade Apple).
2. `tts_say.py` (espeak-ng) → `split_takes.py` → `build_narration.py` → 6 lines, 24.8 s.
3. `prep_assets.py` → board textures (required before the first render).
4. `render.py --size 960x540` → 744 frames in 35 s, 16 MB MP4, h264 + AAC, 24.8 s.

`scripts/check_setup.py` reports `ready`.

## Updating

```bash
git clone --depth 1 https://github.com/Moh4696/cinematic-skill /tmp/cin && \
  rsync -a --exclude __pycache__ /tmp/cin/skills/cinematic-film/ skills/cinematic-film/
# then re-add the "Local install (this server)" section to skills/cinematic-film/SKILL.md
```

Upstream's own installer (`npx skills add Moh4696/cinematic-skill` or `install.sh`) copies into
`~/.config/opencode/skill` only; it does not survive this ephemeral runner, which is why the skill
is vendored into this repo instead.
