---
name: car-reel-style
description: >
  Use the SAVED clean car-reel edit style/template (playbook VIDEO 32: lime-green
  Audi R8 forest-road showcase). Trigger: "car reel template", "clean car showcase
  style", "is style me edit karo", "save kiya hua car reel style", "same angle order
  aur cut pacing". Also use to analyze a new car reel into the same saved playbook:
  detect edit style, beat structure, pacing, text policy and reusable template.
  Watermarks and social handles are ALWAYS ignored — never copied into output.
user-invokable: true
argument-hint: "[video file / link, or 'my footage' to apply the template]"
license: MIT
metadata:
  author: OpenCode Server
  version: "1.0.0"
  category: video
---

# Car Reel Style (saved template)

Ek reference reel ka **edit pattern** save kiya gaya hai — uski awaaz ya handle nahi.
Dono kaam is skill se karo: (A) naya reel analyze karke playbook me save karo,
(B) apni footage par yahi clean-showcase template apply karo.

## Files (repo root se relative)
- `playbooks/car-reel-editing-playbook.md` — 32 analyzed reels; VIDEO 32 = is style ka source.
- `templates/car-reel-clean-showcase.md` — ready shot list + timing table.

## A) Apply the saved style to my footage
1. `templates/car-reel-clean-showcase.md` padho.
2. Apni car ke 6–8 angles shoot karo/karo: `front-detail → front-full → light-macro → rear-3/4 → badge-macro → rear-full → front-full (repeat) → front-3/4 hero hold`.
3. 9:16, ~16s, 7 hard cuts (~1.8s each), aakhri shot 3–4s. Low + locked camera har shot.
4. Beat ~0.55s (~109 BPM) ho to cut ~har 3 beat par. Koi flash/fade/zoom/speed-ramp nahi.
5. **Zero added text.** Sirf car ke apne badge/plate/decal frame me rahen.
6. Natural grade (YAVG ~80), golden hour / wet road reflections. Watermark ya handle lagao hi mat.

## B) Analyze a new reel aur playbook me save karo
1. Technical facts: `ffprobe -v error -show_entries format=duration,size -show_entries stream=codec_name,width,height,r_frame_rate,nb_frames -of json FILE`.
2. Cut timestamps: `ffmpeg -v info -i FILE -vf "select='gt(scene,0.25)',showinfo" -f null - 2>&1 | grep -oP 'pts_time:[0-9.]+'`.
3. Frames: `ffmpeg -y -i FILE -vf "fps=1,scale=360:640" /tmp/opencode/<name>/f_%02d.jpg` — phir `image-vision` skill (`vision.sh`, local `qwen2.5vl:3b` fallback) se har shot ka angle/detail/text describe karo.
4. Text check: `tesseract frame.jpg stdout` — added text ho to verbatim, in-scene badge/plate alag note karo.
5. Luminance: `-vf "fps=10,signalstats,metadata=print:file=yavg.txt"` se YAVG mean/min/max (flash detect).
6. Beat grid: audio ko 8kHz mono s16le karke 0.05s windows me RMS nikalo; autocorrelation se lag ~0.55s = ~109 BPM.
7. Frame-by-frame vision ko blindly trust mat karo — pehle file path confirm karo; agar wo "inline image" kahe ya hallusinate kare to local vision + OCR se cross-check karo.
8. Playbook me append karo: `## VIDEO N — <short name>`, Technical, Format, Hook, Beat structure (timestamps), Pacing, Technique (SAVE KARNE LAYAK), Effort/Reuse. Batch ke end me numbered pattern + QUICK REFERENCE line bhi update karo.
9. File name content guarantee nahi karta (V32 "wedding sign" file me car reel thi) — hamesha frames se analyze karo.

## Honesty rules
- Sirf **technique aur structure** copy karo: angle order, cut grid, detail chain, text policy.
- Kisi creator ke words, voice, handle, watermark ya logo ko replicate nahi karna.
- Jo evidence na ho (speech transcript, BPM, exact plate text) usse "MISSING" ya "approx" likho — guess nahi.

## Setup
Prompt-only skill — koi naya pip/npm/apt package nahi. ffmpeg + tesseract + image-vision already installed hain.
