#!/usr/bin/env python3
"""Clean-cut 10 s 9:16 car reel modelled on the user's own reference video.

Style rules copied from the reference: centred compositions, straight cuts,
subtle slow push-ins, one cross-dissolve, deep blacks / warm yellow lights,
no text, no watermark, no flashes, no RGB split, no whip blur.
Shots are extracted from the supplied reference MP4 (same car, same grade).
"""
import subprocess
from pathlib import Path

SHOTS = Path("/tmp/opencode/ref_reel/shots")
WORK = Path("/tmp/opencode/car_reel_clean")
CLIPS = Path.home() / "work/opencode-server/opencode-server/clips"
OUT = CLIPS / "black_bmw_clean_10s_9x16.mp4"
AUDIO_SRC = Path("/tmp/opencode/ref_reel/audio.wav")
FPS = 30
FRAMES = [24, 21, 21, 21, 18, 21, 21, 21, 30, 27, 27, 56]


def run(cmd):
    print("+", " ".join(str(c) for c in cmd), flush=True)
    proc = subprocess.run([str(c) for c in cmd], stdout=subprocess.DEVNULL,
                          stderr=subprocess.PIPE, text=True)
    if proc.returncode:
        raise RuntimeError(proc.stderr[-3000:])


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    CLIPS.mkdir(parents=True, exist_ok=True)
    clips = []
    for idx, frames in enumerate(FRAMES, 1):
        src = SHOTS / f"shot_{idx:02d}.png"
        out = WORK / f"c{idx:02d}.mp4"
        fc = (
            f"[0:v]zoompan=z='1.0+0.035*on/{frames-1}':"
            "x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
            f"d={frames}:s=1080x1920:fps=30"
        )
        if idx == 12:
            fc += ",fade=t=out:st=1.45:d=0.40"
        fc += "[v]"
        run(["ffmpeg", "-y", "-i", src, "-filter_complex", fc, "-map", "[v]",
             "-frames:v", frames, "-r", FPS, "-pix_fmt", "yuv420p",
             "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-an", out])
        clips.append(out)

    def concat(group, name):
        listing = WORK / f"{name}.txt"
        listing.write_text("".join(f"file '{p}'\n" for p in group))
        merged = WORK / f"{name}.mp4"
        run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", listing,
             "-c", "copy", merged])
        return merged

    a = concat(clips[:8], "a")
    b = concat(clips[8:], "b")
    blended = WORK / "blended.mp4"
    run(["ffmpeg", "-y", "-i", a, "-i", b,
         "-filter_complex", "[0:v][1:v]xfade=transition=fade:duration=0.25:offset=5.35[v]",
         "-map", "[v]", "-c:v", "libx264", "-preset", "medium", "-crf", "17",
         "-pix_fmt", "yuv420p", blended])
    run(["ffmpeg", "-y", "-i", blended, "-i", AUDIO_SRC,
         "-af", "apad,atrim=0:10,afade=t=out:st=9.7:d=0.3",
         "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac",
         "-b:a", "192k", "-shortest", OUT])
    print(OUT)


if __name__ == "__main__":
    main()
