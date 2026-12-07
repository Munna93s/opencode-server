# Download stack: yt-dlp + PO tokens (reviewed 2026-12-07)

Four repos were sent together. They are one stack, not four separate tools.

| Repo | Verdict | Why |
|---|---|---|
| `yt-dlp/yt-dlp` | ✅ installed | The downloader itself. Already pinned in `requirements.txt`; bumped to 2026.12.06 |
| `Brainicism/bgutil-ytdlp-pot-provider` | ✅ installed | Mints YouTube PO tokens for yt-dlp. Plugin via pip, provider is a local Node server |
| `grqz/yt-dlp-apple-webkit-jsi` | ❌ skipped | Needs **Apple's WebKit** — macOS/iOS only. This is Linux |
| `grqz/ssl_imp` | ❌ skipped | A C/OpenSSL experiment for a Chrome TLS fingerprint; OpenSSL 3.6+, no licence, no releases. yt-dlp already has `--impersonate` via curl_cffi |

## What is wired up

```
scripts/ytdlp.sh            wrapper: PO-token server + --js-runtimes node + cookies + sane -f/-o
scripts/bgutil-pot.sh       start|stop|status|ensure for the PO-token server
tools/bgutil-pot/           provider source (server only); node_modules + build are gitignored
requirements.txt            yt-dlp==2026.12.06, bgutil-ytdlp-pot-provider==2.0.2
setup.sh                    installs the plugin via pip, prepares and starts the provider
```

The provider binds to `127.0.0.1:4416` only (loopback). It is not exposed.

## Verified here (2026-12-07)

```
yt-dlp --version                                  → 2026.12.06
bgutil-pot.sh status                              → running on 127.0.0.1:4416
yt-dlp -v … | grep "PO Token Providers"           → bgutil:http-2.0.2 (external)
archive.org item                                  → resolved 720p, download works
tiktok public video                               → resolved, download works
youtube (this VM, no cookies)                     → ERROR "Sign in to confirm you're not a bot"
```

## The honest limit

This VM is a **GitHub datacenter IP**. YouTube blocks that class of IP and a PO
token does **not** lift an IP-level block — the bgutil README says so itself.
So on YouTube here:

- PO tokens + `--js-runtimes node` reduce bot checks and fix the "missing
  formats / no JS runtime" degradation;
- **cookies are still required.** Export them once from your own browser
  (`Get cookies.txt LOCALLY` extension, Netscape format) and save to
  `~/.config/yt-dlp/cookies.txt`; `scripts/ytdlp.sh` picks the file up
  automatically, or point `YTDLP_COOKIES` at it.
- Cookies are per-account secrets. Do not commit them, do not paste them into a
  chat, and prefer a throwaway account if you are worried.
- Without cookies, use open sources: archive.org, TikTok public posts, direct
  mp4/hls links, and your own screen recordings.

## Usage

```bash
scripts/ytdlp.sh "https://archive.org/details/BigBuckBunny_124"
scripts/ytdlp.sh -f "bv*[height<=1080]+ba/b[height<=1080]" "URL"
scripts/ytdlp.sh --simulate --print "%(title)s %(duration)s" "URL"   # metadata only
scripts/ytdlp.sh --cookies ~/my-cookies.txt "https://www.youtube.com/watch?v=..."
scripts/bgutil-pot.sh status
```

Downloads land in `/tmp/opencode/downloads/<uploader_id>/` by default
(`YTDLP_OUTDIR` overrides). Media stays local; nothing goes to GitHub.

## Why not the other two, in more detail

- **apple-webkit-jsi**: a plugin that solves YouTube's n/sig challenges by
  calling Apple's WebKit JavaScriptCore. Requires iOS/iPadOS 14+ or macOS 11+.
  Nothing to compile on Linux, so it cannot work here — not a preference.
- **ssl_imp**: a small C program that reproduces Chrome's TLS fingerprint with
  OpenSSL 3.6 + brotli, built with CMake. It has no licence file, no releases,
  and 30 lines of README. yt-dlp already impersonates browsers through
  `curl_cffi` (`--impersonate chrome`), which is maintained and safer. Revisit
  only if a site demands a TLS fingerprint that curl_cffi cannot produce.
