# Video toolchain: Hypit vs ArtCraft editors

Both are installed and both stay. Pick by the job, not by preference.

| Job | Use | Why |
|---|---|---|
| Aapki footage/recording ko **edit** karna: cut, trim, ripple, speed, transitions | **FilmCraft** (`filmcraft-cli`) | Real timeline engine, 748 commands, H.264 export, fastest on this VM |
| **Captions/subtitles** burned in, styled, timed | **FilmCraft** caption tracks | Native Subtitle/CEA-608/CEA-708 tracks with fonts, colour, background, margin |
| Colour grading, audio mix, EQ/compressor/limiter, ducking | **FilmCraft** | Lumetri + real mixer, keyframable |
| Thumbnail, cover, post images, batch grading, PSD | **PhotoCraft** (`photocraft-cli`) | Layers, masks, adjustment layers, batch actions |
| Motion-graphic intro, lower third, VFX comp, keyframed typography | **EffectCraft** (`effectcraft-cli`) | 308 effects, comps, templates, headless render |
| Naya video **compose/author** from scratch: code-drawn scenes, timing, semantic layout, 9:16 reel structure | **Hypit** | Authored compositions (SVML/SVS), scene-per-beat, renders via Chromium |
| Kisi viral video ka **structure clone** karke apna material daalna | **Hypit** | Reference-video reading + transformations |
| AI-generated b-roll / images / voice | **Hypit + paid provider** | Only paid path in the stack; skip unless the user asks |
| Screen/website capture into a video | **Hypit** (browser capture) | Built-in capture with timing |

## Default order for a reel

1. **Hypit** — composition: scene order, on-screen text, beat timing, motion.
2. **EffectCraft** — anything that needs a real comp: intro, lower third, transitions.
3. **FilmCraft** — assemble everything: timeline, captions, colour, audio, export 9:16.
4. **PhotoCraft** — cover/thumbnail, and stills used inside the video.

## Hard facts to remember

- Neither needs a display. All commands are CLI; Hypit's Chromium render is headless.
- ArtCraft = **free forever**, CPU render ~14 fps at 1080x1920, no API key.
- Hypit = free for code-rendered visuals and supplied footage; **paid** only when a generated image/video/voice is requested (HypiHub or BYOK).
- Don't run the ArtCraft **GUI** binaries here — no X/Wayland. CLI only.
- Don't paste live HypiHub login codes into shared chats; treat the one-time
  `<code>#<state>` as a secret.

## Where things live

- `skills/hypit/` + `/usr/local/bin/hypit` — docs in `templates/hypit-skill.md`
- `scripts/artcraft.sh`, `skills/artcraft-editors/` — docs in `templates/artcraft-tools.md`
- Both restored/installed by `setup.sh` on boot.
