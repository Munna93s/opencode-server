# Repo review: storytold/craft-anything (checked 2026-12-07)

**Verdict: not installed. Useful later only if the task is cloning/studying an
existing app, website or game. Not a general "build me an app" tool.**

## What it is

Craft Anything by the ArtCraft team (`storytold`) — "understand how any software
works, and craft your own". A pure-Rust reverse-engineering engine with 320 tools
(native, .NET, Java, Android, Apple, Electron/JS, websites, firmware, packet
captures, databases, game files; own disassembler/decompiler, optional Ghidra)
exposed three ways: an egui desktop app, a CLI, and an MCP server.

Workflow: **Study → Build → Check → Ready**. It inspects a target with evidence,
a coding agent builds a new project, then the build is compared against the
original (three screen widths for sites, self-tests for games) and refined.

Two modes: **Clean room** (default; refuses tools that read the original's code,
works only from visible evidence) and **Deep** (all tools, private use).

## Facts

- Repo: <https://github.com/storytold/craft-anything> · site <https://getartcraft.com/>
- Created 2026-10-31, pushed 2026-12-07 · 49.9k stars, 9.9k forks, 579 open issues
- Rust ~15.8 MB · MIT OR Apache-2.0 (brand assets have their own license)
- Latest release at review time: **v0.6.1** (2026-11-12), Linux x86_64 AppImage /
  deb / rpm / tar.gz ~63–68 MB, plus macOS/Windows/FreeBSD and a WASM viewer
- Status: **early alpha** by the authors' own statement

## Why it was not installed here

| Constraint | Effect |
|---|---|
| Desktop app is an egui GUI | This VM is headless; would need xvfb to run the workbench |
| Building needs a coding agent | Claude Code is the first-class builder; OpenCode is ACP-switchable but "not yet verified live"; Codex adapter unverified |
| CPU-only | Rebuilds would be slow |
| Generated images/3D | Opt-in, needs the user's own fal.ai key (same API-cost issue as hypit) |
| Early alpha | 579 open issues; not a production dependency |

The CLI itself installs fine headless from the prebuilt tarball and `doctor` runs
without a display. That is the cheap way to trial it if a concrete need appears.

## Where it would genuinely help

- "Make me a version of *that* website/app/game" — clone a reference, then refine
- "How does this app/binary work?" — Deep-mode investigation with evidence
- Fast UI recreation from screenshots/layout evidence (clean-room)

## Where it does not help

- New app from a blank idea (weaker than a normal coding agent)
- Backend, database, auth, payments, deployment
- Reels/video/captions — that is not this repo

Related ArtCraft repos that are video/creative rather than RE: FilmCraft (video
editing, color, sound), EffectCraft (motion graphics/VFX), PhotoCraft,
SoundCraft, plus ~12 more "Craft" apps. Not reviewed or installed.

## Safety notes from the README

- "Installing dependencies runs code" — npm runs package install scripts by
  default; Craft Anything asks before unfamiliar command kinds, and `always
  allow` for npm covers all later npm commands.
- Clean room is a policy the tool enforces on itself, **not** an OS sandbox.
- Use only on software you own or may examine; it does not bypass DRM, logins
  or anti-cheat. Rebuilds do not copy logos/photos/text without confirmation.

## If we install later

```bash
ver=0.6.1
curl -fLO "https://github.com/storytold/craft-anything/releases/download/v$ver/craft-anything-$ver-linux-x86_64.tar.gz"
tar xzf "craft-anything-$ver-linux-x86_64.tar.gz"
# then run the bundled craft-anything-cli doctor (no display needed)
```

Prefer the prebuilt tarball over `cargo run --release` (Rust 1.97+ and a long
build). Nothing was added to `setup.sh` / `requirements.txt` because this is a
review, not an install.
