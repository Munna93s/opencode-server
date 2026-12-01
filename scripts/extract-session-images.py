#!/usr/bin/env python3
"""Extract image attachments stored inline in OpenCode session messages.

The active model may be text-only and reject image input. OpenCode still keeps
the image parts in session history as inline base64. This tool pulls them out
to ~/image-inbox so the image-vision helpers (`see`, `vision.sh`, watcher) can
read them, regardless of which model is selected.

Usage:
  python3 scripts/extract-session-images.py                 # current session
  python3 scripts/extract-session-images.py --session ses_x # specific session
  python3 scripts/extract-session-images.py --all           # every session
"""
import argparse
import base64
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

INBOX = Path.home() / "image-inbox"
STATE = Path("/tmp/opencode/extracted-session-images.tsv")
MANIFEST = INBOX / "SESSION_IMAGES.md"
MIME_EXT = {
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/gif": ".gif",
}


def api(path):
    proc = subprocess.run(
        ["opencode", "api", "get", path],
        capture_output=True,
        text=True,
        timeout=120,
    )
    if proc.returncode != 0:
        return None
    return json.loads(proc.stdout)


def session_ids(current, all_sessions):
    # Permanent recovery: if no explicit session is available, scan recent sessions
    # rather than failing. Chat attachments live in session history even when a
    # text-only model rejected them.
    if all_sessions or not current:
        response = api("/api/session?limit=100")
        data = response.get("data") if isinstance(response, dict) else response
        if not isinstance(data, list):
            return [] if not current else [current]
        ids = [s.get("id") for s in data if isinstance(s, dict) and s.get("id")]
        return ids or ([current] if current else [])
    return [current]


def walk_images(node):
    """Yield dicts with base64 data and mime from any nesting depth."""
    if isinstance(node, dict):
        mime = str(node.get("mime") or "").split(";")[0].strip().lower()
        data = node.get("data")
        if mime.startswith("image/") and isinstance(data, str) and len(data) > 100:
            yield {"mime": mime, "data": data}
        uri = node.get("uri")
        if isinstance(uri, str) and uri.startswith("data:image/"):
            head, _, payload = uri.partition(",")
            mime = head[5:].split(";")[0]
            if payload:
                yield {"mime": mime, "data": payload}
        for value in node.values():
            yield from walk_images(value)
    elif isinstance(node, list):
        for value in node:
            yield from walk_images(value)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--session", default=os.environ.get("OPENCODE_SESSION_ID"))
    ap.add_argument("--all", action="store_true", help="scan all sessions")
    ap.add_argument("--out", default=str(INBOX))
    args = ap.parse_args()

    out = Path(args.out).expanduser()
    out.mkdir(parents=True, exist_ok=True)
    STATE.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if STATE.exists():
        done = {line.strip() for line in STATE.read_text().splitlines() if line.strip()}

    ids = session_ids(args.session, args.all)
    if not ids:
        print("No sessions found via opencode API. Is opencode server running?", file=sys.stderr)
        return 1

    saved = []
    seen = []
    for sid in ids:
        response = api(f"/api/session/{sid}/message")
        messages = response.get("data") if isinstance(response, dict) else response
        if not isinstance(messages, list):
            continue
        for m_idx, message in enumerate(messages):
            for p_idx, image in enumerate(walk_images(message)):
                try:
                    raw = base64.b64decode(image["data"], validate=False)
                except Exception:
                    continue
                if len(raw) < 1024:
                    continue
                digest = hashlib.sha256(raw).hexdigest()
                seen.append((digest, sid, m_idx, p_idx))
                if digest in done:
                    continue
                ext = MIME_EXT.get(image["mime"], ".img")
                path = out / f"attachment_{digest[:12]}{ext}"
                path.write_bytes(raw)
                with STATE.open("a") as handle:
                    handle.write(digest + "\n")
                done.add(digest)
                saved.append(path)

    lines = [
        "# Images extracted from OpenCode session history",
        "",
        f"Total image parts seen: {len(seen)}; newly saved: {len(saved)}",
        "",
    ]
    for path in sorted(out.glob("attachment_*")):
        lines.append(f"- `{path}`")
    MANIFEST.write_text("\n".join(lines) + "\n")

    for path in saved:
        print(path)
    print(f"Extracted {len(saved)} image(s) into {out}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
