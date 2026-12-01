# dramabox-dl

Dramabox link / bookId / title → episode `.mp4` files, with resume, retry and a
manifest. Built on the unofficial [`@zhadev/dramabox`](https://github.com/zhadevv/dramabox)
client (MIT, © zhadevv).

> **Personal offline viewing only.** Episodes the service marks VIP/locked are
> listed but **skipped** — this tool does not bypass any paywall or DRM. Files
> stay on your device; do not redistribute them.

## Why a separate wrapper

The upstream API sits behind Akamai and **blocks datacenter / VPS IPs with HTTP
403**. That means it works from a normal home or mobile connection, and does not
work from most cloud servers unless you pass a residential proxy. The video CDN
itself is reachable — the blocker is the metadata API that issues the signed
`mp4` links.

## Usage

```bash
cd tools/dramabox
npm install

# 1) what episodes exist?
node dramabox-dl.mjs "https://www.dramaboxdb.com/..." --list

# 2) download everything
node dramabox-dl.mjs "https://www.dramaboxdb.com/..."

# 3) only a range, custom folder
node dramabox-dl.mjs 41000107296 --from 1 --to 10 --out ./my-drama

# 4) behind a residential proxy
node dramabox-dl.mjs 41000107296 --proxy http://user:pass@1.2.3.4:8080

# 5) search by title instead of a link
node dramabox-dl.mjs "Istriku Tiga"
```

Input can be a full/share link, a bare `bookId`, or a drama title (first search
hit is used). Any 8+ digit number in the link is treated as the `bookId`.

Options: `--list --from --to --out --lang --proxy --retry --force --json
--selftest`.

## Output

```
dramabox/<bookId>-<slug>/
  EP001.mp4
  EP002.mp4
  _manifest.json      # drama meta + per-episode status/bytes
```

`_manifest.json` doubles as the resume ledger: re-running skips files that
already exist (`--force` re-downloads).

## How it behaves

- `.part` files are kept on failure and resumed with `Range` on the next run.
- Signed `mp4` links expire; on `403` the tool asks the API for a fresh link once
  and retries.
- Locked/VIP episodes are reported as `locked`, never fetched.
- Progress bar only when stdout is a TTY (clean output in pipes/CI).
- Exit code `1` if any episode failed.

## Self-test (no network needed)

```bash
node dramabox-dl.mjs --selftest
```

Spins up a local HTTP server with `Range` support and verifies: fresh download,
resume from 50 % (byte-identical), skip-existing.

## Dev fixture mode

`DRAMABOX_DL_FIXTURE=<file.json>` replaces the API client with a recorded
response set, so the orchestration (naming, locked skipping, manifest) can be
tested without touching the network. See the fixture shape used in tests:

```json
{ "bookId": "41000107296", "name": "Drama Name",
  "chapters": [ { "chapterIndex": 1, "chapterName": "Episode 1",
                  "videoPath": "https://…/ep1.mp4", "isCharge": 0 } ] }
```

## On a phone (Android, gallery)

```bash
pkg install nodejs -y
cd tools/dramabox && npm install
node dramabox-dl.mjs "<link>" --out ~/storage/shared/DCIM/Dramabox
```

Grant storage permission once with `termux-setup-storage`. Downloaded mp4s then
show up in the gallery.
