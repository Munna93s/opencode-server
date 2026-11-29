#!/usr/bin/env python3
"""Build the 10 s 9:16 beat-synced car reel from the four reference stills.

Strict car lock: the original pixels are only zoomed/panned/shaken/lit; no
generative redesign. Grey references are graded to glossy black.

  img1 = front      attachment_1a714ede6476.jpg
  img2 = front 3/4  attachment_713a0323e7fb.jpg
  img3 = rear       attachment_550b4195f20f.jpg
  img4 = logo       attachment_e98d9f74ed27.jpg
"""
import os
import struct
import subprocess
import zlib
from pathlib import Path

INBOX = Path.home() / "image-inbox"
WORK = Path("/tmp/opencode/car_reel")
CLIPS = Path.home() / "work/opencode-server/opencode-server/clips"
OUT = CLIPS / "black_bmw_10s_9x16.mp4"
FPS = 30
W, H = 1080, 1920

SRC = {
    1: INBOX / "attachment_1a714ede6476.jpg",
    2: INBOX / "attachment_713a0323e7fb.jpg",
    3: INBOX / "attachment_550b4195f20f.jpg",
    4: INBOX / "attachment_e98d9f74ed27.jpg",
}


def run(cmd):
    print("+", " ".join(str(c) for c in cmd), flush=True)
    proc = subprocess.run([str(c) for c in cmd],
                          stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                          text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg failed ({proc.returncode}):\n{proc.stderr[-4000:]}")


def png_chunk(kind, data):
    return (struct.pack(">I", len(data)) + kind + data
            + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff))


def write_png(path, width, height, rows):
    raw = b"".join(b"\x00" + bytes(row) for row in rows)
    data = (b"\x89PNG\r\n\x1a\n"
            + png_chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
            + png_chunk(b"IDAT", zlib.compress(raw, 6))
            + png_chunk(b"IEND", b""))
    Path(path).write_bytes(data)


def radial_png(path, w, h, rgb, power=1.7):
    cx, cy = w / 2, h / 2
    radius = min(w, h) / 2
    rows = []
    for y in range(h):
        row = bytearray()
        for x in range(w):
            d = ((x - cx) ** 2 + (y - cy) ** 2) ** 0.5 / radius
            a = int(255 * max(0.0, 1.0 - d) ** power)
            row += bytes((rgb[0], rgb[1], rgb[2], a))
        rows.append(row)
    write_png(path, w, h, rows)


def sweep_png(path, w, h):
    rows = []
    for y in range(h):
        row = bytearray()
        for x in range(w):
            a = int(190 * max(0.0, 1.0 - abs(x - w / 2) / (w / 2)) ** 2)
            row += bytes((235, 248, 255, a))
        rows.append(row)
    write_png(path, w, h, rows)


def solid_png(path, w, h, rgb):
    row = bytes((*rgb, 255)) * w
    write_png(path, w, h, [row] * h)


def build_base(src_num, grey):
    src = SRC[src_num]
    out = WORK / f"base{src_num}.png"
    grade = ("curves=all='0/0 0.22/0.13 0.5/0.36 0.78/0.66 1/1',"
             "colorbalance=rs=-0.03:gs=0.0:bs=0.055:rm=0.02:bm=-0.02,"
             "eq=saturation=0.78:contrast=1.18:brightness=-0.04") if grey else (
             "eq=saturation=0.92:contrast=1.12,colorbalance=bs=0.03:bh=-0.02")
    fc = (
        f"[0:v]scale={W}:-2:flags=lanczos,{grade},unsharp=5:5:0.35[fg];"
        f"[0:v]scale={W}:-2,gblur=sigma=45,eq=brightness=-0.42:saturation=0.35,{grade}[bg];"
        f"[bg][fg]overlay=(W-w)/2:(H-h)/2,format=yuv420p[v]"
    )
    run(["ffmpeg", "-y", "-i", src, "-filter_complex", fc,
         "-map", "[v]", "-frames:v", "1", out])
    return out


def render(name, frames, fc, extra_inputs=()):
    target = WORK / f"{name}.mp4"
    if target.exists() and os.environ.get("REEL_SKIP_EXISTING") == "1":
        print(f"skip {target.name}", flush=True)
        return target
    cmd = ["ffmpeg", "-y", "-i", WORK / "base_used.png"]
    for p in extra_inputs:
        cmd += ["-loop", "1", "-i", p]
    cmd += ["-filter_complex", fc, "-map", "[v]",
            "-frames:v", frames, "-r", FPS, "-pix_fmt", "yuv420p",
            "-c:v", "libx264", "-preset", "medium", "-crf", "18",
            "-an", WORK / f"{name}.mp4"]
    run(cmd)
    return WORK / f"{name}.mp4"


def alpha_fades(starts_ends):
    parts = []
    for st, d in starts_ends:
        parts.append(f"fade=t=in:alpha=1:st={st}:d={min(d,0.12)}")
        parts.append(f"fade=t=out:alpha=1:st={st+d}:d={min(d,0.12)}")
    return ",".join(parts)


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    CLIPS.mkdir(parents=True, exist_ok=True)

    rad_y = WORK / "glow_yellow.png"
    rad_r = WORK / "glow_red.png"
    sweep = WORK / "sweep.png"
    white = WORK / "white.png"
    radial_png(rad_y, 300, 300, (255, 196, 64))
    radial_png(rad_r, 340, 240, (255, 32, 24), power=2.0)
    sweep_png(sweep, 320, H)
    solid_png(white, W, H, (255, 255, 255))

    base1 = build_base(1, grey=False)
    base2 = build_base(2, grey=True)
    base3 = build_base(3, grey=True)
    base4 = build_base(4, grey=False)

    segs = []

    def use(base):
        (WORK / "base_used.png").write_bytes(base.read_bytes())

    # 0.0-1.5 s: silhouette, slow push-in, two flickers then headlights on.
    use(base1)
    fc = (
        "[0:v]zoompan=z='1.0+0.10*on/44':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
        "d=45:s=1080x1920:fps=30,split=2[base][base2];"
        "[base]eq=brightness=-0.42:contrast=1.5:saturation=0.45[dark];"
        "[base2]format=rgba,fade=t=in:alpha=1:st=0.90:d=0.30[bright];"
        "[dark][bright]overlay=0:0:format=auto[lit];"
        f"[1:v]format=rgba,{alpha_fades([(0.82,0.05),(1.02,0.05),(1.18,0.30)])}[gl];"
        "[lit][gl]overlay=x=82:y=830:format=auto[g2];"
        f"[2:v]format=rgba,{alpha_fades([(0.82,0.05),(1.02,0.05),(1.18,0.30)])}[gr];"
        "[g2][gr]overlay=x=692:y=830:format=auto[v]"
    )
    segs.append(render("s1", 45, fc, (rad_y, rad_y)))

    # 1.5-2.5 s: left headlight, hard cut to right, flash on each cut.
    use(base1)
    fc = (
        "[0:v]zoompan=z=2.25:x='if(lt(on,15),231-iw/(2*zoom),842-iw/(2*zoom))':"
        "y='980-ih/(2*zoom)':d=30:s=1080x1920:fps=30[zoom];"
        f"[1:v]format=rgba,{alpha_fades([(0.0,0.03),(0.50,0.03)])}[fl];"
        "[zoom][fl]overlay=0:0:format=auto[v]"
    )
    segs.append(render("s2", 30, fc, (white,)))

    # 2.5-3.5 s: crash zoom full front -> grille.
    use(base1)
    fc = (
        "[0:v]zoompan=z='1.0+1.85*on/29':x='399-iw/(2*zoom)':y='961-ih/(2*zoom)':"
        "d=30:s=1080x1920:fps=30,tmix=frames=2[v]"
    )
    segs.append(render("s3", 30, fc))

    # 3.5-4.5 s: logo snap zoom, light sweep, zoom-through.
    use(base4)
    fc = (
        "[0:v]zoompan=z='1.30+1.30*on/29':x='470-iw/(2*zoom)':y='995-ih/(2*zoom)':"
        "d=30:s=1080x1920:fps=30[zoom];"
        "[1:v]format=rgba,fade=t=in:alpha=1:st=0.10:d=0.10,"
        "fade=t=out:alpha=1:st=0.45:d=0.18[sw];"
        "[zoom][sw]overlay=x='-320+1400*t':y=0:format=auto[v]"
    )
    segs.append(render("s4", 30, fc, (sweep,)))

    # 4.5-5.5 s: front wheel close-up, fast whip pan with motion blur.
    use(base2)
    fc = (
        "[0:v]zoompan=z=2.05:x='335-iw/(2*zoom)+150*on/29':y='1083-ih/(2*zoom)':"
        "d=30:s=1080x1920:fps=30,gblur=sigma=3,tmix=frames=3[v]"
    )
    segs.append(render("s5", 30, fc))

    # 5.5-7.0 s: BEAT DROP - white flash, punch-out, shake, RGB split.
    use(base2)
    fc = (
        "[0:v]zoompan=z='1.50-0.50*on/44':"
        "x='iw/2-(iw/zoom/2)+7*sin(on*1.1)':y='ih/2-(ih/zoom/2)+5*sin(on*0.9)':"
        "d=45:s=1080x1920:fps=30,chromashift=crh=3:cbh=-2[zoom];"
        "[1:v]format=rgba,fade=t=in:alpha=1:st=0:d=0.01,"
        "fade=t=out:alpha=1:st=0.05:d=0.10[fl];"
        "[zoom][fl]overlay=0:0:format=auto[v]"
    )
    segs.append(render("s6", 45, fc, (white,)))

    # 7.0-8.5 s: rear whip pan, tail lights glow, very slow push-in.
    use(base3)
    fc = (
        "[0:v]zoompan=z='1.0+0.12*on/44':"
        "x='iw/2-(iw/zoom/2)-95*(1-min(1,on/6))':"
        "y='ih/2-(ih/zoom/2)':d=45:s=1080x1920:fps=30,tmix=frames=2[zoom];"
        f"[1:v]format=rgba,{alpha_fades([(0.10,0.35)])}[rl];"
        "[zoom][rl]overlay=x=50:y=840:format=auto[g1];"
        f"[2:v]format=rgba,{alpha_fades([(0.10,0.35)])}[rr];"
        "[g1][rr]overlay=x=695:y=840:format=auto[v]"
    )
    segs.append(render("s7", 45, fc, (rad_r, rad_r)))

    # 8.5-10.0 s: hero front, headlights on, slow zoom out, fade to black.
    use(base1)
    fc = (
        "[0:v]zoompan=z='1.15-0.15*on/44':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
        "d=45:s=1080x1920:fps=30[zoom];"
        "[1:v]format=rgba,fade=t=in:alpha=1:st=0:d=0.20[gl];"
        "[zoom][gl]overlay=x=82:y=830:format=auto[g2];"
        "[2:v]format=rgba,fade=t=in:alpha=1:st=0:d=0.20[gr];"
        "[g2][gr]overlay=x=692:y=830:format=auto[lit];"
        "[lit]fade=t=out:st=1.10:d=0.40[v]"
    )
    segs.append(render("s8", 45, fc, (rad_y, rad_y)))

    # Concatenate and attach the generated 128 BPM instrumental.
    listing = WORK / "concat.txt"
    listing.write_text("".join(f"file '{p}'\n" for p in segs))
    merged = WORK / "merged.mp4"
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", listing,
         "-c", "copy", merged])
    run(["ffmpeg", "-y", "-i", merged, "-i", "/tmp/opencode/phonk128.wav",
         "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac",
         "-b:a", "192k", "-shortest", OUT])
    print(OUT)


if __name__ == "__main__":
    main()
