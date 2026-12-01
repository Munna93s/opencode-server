---
name: dramabox
description: Dramabox (short-drama app) link/bookId/title se episode mp4 download karne ke liye. Use when the user shares a dramaboxdb.com link, a bookId, or a drama title and wants the episodes saved as files. Covers `dramabox-dl` usage, resume/retry, the Akamai 403 datacenter-IP block, and VIP/locked episode handling. Personal offline viewing only.
---

# dramabox — episode downloader

Tool: `tools/dramabox/dramabox-dl.mjs` (Node ≥18, wrapper: `scripts/dramabox`).
Phone/server script: `tools/dramabox/dramabox-phone.mjs` (standalone, `@zhadev/dramabox`).
Upstream client: [`@zhadev/dramabox`](https://github.com/zhadevv/dramabox) v0.0.3 (MIT, © zhadevv).
Full docs: `tools/dramabox/README.md`.

## Kaam kaise karein

```bash
scripts/dramabox "<link | bookId | title>" --list      # episode list
scripts/dramabox "<link>"                              # sab download
scripts/dramabox "<link>" --from 1 --to 10 --out DIR   # range
scripts/dramabox "<link>" --proxy http://user:pass@host:port
scripts/dramabox --selftest                            # engine test (offline)
```

Output: `<out>/EP001.mp4 …` + `_manifest.json` (resume ledger + per-episode status).
Defaults: `--out dramabox/<bookId>-<slug>`, language `in`, 3 retries.

## Phone / home network par (jab server IP block ho)

Datacenter IP 403 khata hai, par ghar/mobile (residential) IP par script direct
chalta hai — Termux bhi. Script `node_modules` ke saath same folder me rakhein:

```bash
mkdir -p ~/db && cd ~/db
npm init -y && npm i @zhadev/dramabox
# dramabox-phone.mjs yahin copy/download karein
node dramabox-phone.mjs <bookId> [from] [to] [outDir]

# Termux example (pehle: termux-setup-storage)
node dramabox-phone.mjs 42000021499 1 10 /sdcard/Download/Dramabox
```

Har episode ke liye pehle mobile API (`getStreamUrl`) try hota hai, phir web
scraper; download resumable hai (`.part`). VIP/locked episodes skip.

## Pehle ye check karein (bada catch)

`sapi.dramaboxdb.com` Akamai ke peeche hai aur **datacenter / VPS IPs ko 403**
deta hai. Is GitHub runner server se download **nahi hoga** — residential IP
(home/mobile) ya `--proxy` chahiye. Error aaye to hint bhi wahi print hota hai.

Test order:
1. `scripts/dramabox --selftest` → engine theek hai ya nahi (network-free).
2. `scripts/dramabox "<link>" --list` → 403 aaya to network/proxy ka issue hai,
   tool ka nahi.

## Rules

- **VIP/locked episodes skip hote hain** — paywall/DRM bypass nahi hota.
- Sirf personal offline viewing; redistribute/upload nahi. GitHub par media
  upload karne ki hard rule already hai (AGENTS.md).
- Bulk scraping default nahi hai; ek drama, `--from/--to` se range.
- Download links dena ho to local file server + Cloudflare quick tunnel
  (port 8390) — GitHub release asset kabhi nahi.

## Failure modes

| Symptom | Matlab |
|---|---|
| `HTTP 403` on `--list` | Akamai IP block → home network ya `--proxy` |
| `HTTP 403` mid-download | signed link expire → tool khud refresh karke retry karta hai |
| `HTTP 404 (episode gone)` | episode CDN se hat gaya |
| `skipped (VIP/locked)` | paid episode, skip by design |
| `no drama found` | title search ka result nahi → link ya bookId dein |
