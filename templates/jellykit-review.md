# Site review: jellykit.site (checked 2026-12-07)

**Verdict: nothing to install. Good bookmark for the user's own browser; not a
server tool.** It is a closed-source Next.js site, not a repo — there is no
binary, CLI, API or MCP server to wire into this workspace.

## What it is

A toolbox site that runs entirely client-side: 546 tools across images (99),
PDF (62), data (38), developer (134), text (69), design (45), files (17),
utilities (91), business (32), social (33), security (36) and media (41).
No account, no upload — files are processed with browser APIs. Next.js + PWA
(`manifest.webmanifest`, standalone display), so it can be "installed" as an
app in the browser and keeps working offline once loaded. 2104 URLs in the
sitemap. Made by Abhinav Jha.

## Useful pages for this user's work (all HTTP 200 at review time)

Reels / social:
- `/tools/instagram-story-image/` — 1080x1920 with safe areas
- `/tools/social-image-maker/`, `/tools/instagram-post-image/`
- `/tools/youtube-thumbnail-image/` — 1280x720 covers
- `/tools/caption-formatter/` — Instagram-safe line breaks
- `/tools/social-character-counter/` — live limits per platform

Video:
- `/tools/video-trim/`, `/tools/video-crop/` (1:1, 9:16, 4:5, 16:9)
- `/tools/video-compress/`, `/tools/extract-audio/`
- `/tools/video-frames/`, `/tools/video-thumbnails/`, `/tools/video-to-gif/`

Stills / assets:
- `/tools/photo-editor/`, `/tools/image-compress/`, `/tools/image-convert/`
- `/tools/batch-resize/`, `/tools/screenshot-studio/`

## Why it is not installed here

| Reason | Detail |
|---|---|
| Not a program | Browser sandbox only; no CLI, no API, no MCP, no repo |
| Closed source | No GitHub repository; nothing to audit or vendor |
| Redundant here | ffmpeg covers trim/crop/compress/extract-audio/frames; PhotoCraft covers images and covers; FilmCraft covers editing |
| Needs a browser tab | This server is headless; the user's own device is the right place for it |

Driving it through headless Chromium on the server is technically possible but
strictly worse than the local CLIs: no scripting contract, no batch, and every
run depends on the site staying up.

## Honest limits

- "Nothing leaves your device" is a claim about browser APIs; the page itself is
  remote code, so it is not an audit-free guarantee.
- Free, ad/sponsor supported. As with any site, do not paste secrets into it.
- Quality of individual tools is uneven — it is a broad toolbox, not a
  specialist editor.

## If we ever need one of these jobs

Use the local equivalents instead, so the result is scriptable and offline:

| Jellykit tool | Local equivalent |
|---|---|
| Video trim / crop / compress | `ffmpeg` (see `skills/artcraft-editors`) |
| Extract audio, frames, GIF | `ffmpeg` |
| Cover / thumbnail / story image | `photocraft-cli`, `filmcraft-cli render` |
| Caption text + line breaks | plain text + FilmCraft caption tracks |
| Screenshot framing | `screenshot-studio` style layout via HTML + Chrome |

Keep the site as a shortcut in the user's browser for quick one-off jobs when
the server is not in the loop.
