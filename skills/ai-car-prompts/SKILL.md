---
name: ai-car-prompts
description: >
  Use for AI car image/video prompts: supercar, classic/muscle, drift/rolling-shot,
  concept/cyberpunk, off-road and EV scenes. Trigger: "AI car prompt", "car image
  prompt", "generate supercar image", "drift prompt", "EV car prompt", "zsky car
  prompts", "prompts se car image banau". Gives an 18-prompt catalog, the reusable
  prompt formula, and routes to local ComfyUI/Open-Sora or ZSky AI for generation.
user-invokable: true
argument-hint: "[car type / scene, e.g. 'supercar in rain' or 'drift']"
license: MIT
metadata:
  author: OpenCode Server
  version: "1.0.0"
  category: image
  source: "https://zsky.ai/blog/ai-car-prompts (published 2026-03-22)"
---

# AI Car Prompts (18 automotive scenes)

ZSky AI blog ke automotive prompt examples ka local, credited catalog. Prompt-only skill — koi API key nahi chahiye. Image banana ho to niche ka generator choose karo; ye skill **prompt aur formula** handle karti hai.

## Files
- `templates/ai-car-prompts.md` — source URL, attribution aur license note.

## Reusable formula
`[vehicle + era/type] + [setting] + [angle/stance] + [lighting + reflections/texture] + [motion cue] + [photography style] + [mood]`

- Speed batane ke liye: motion blur, panning blur (car sharp, background streaked), tire smoke, low camera angle.
- EV prompts me exhaust/heat-haze **hatao**; uski jagah underbody glow, charging-port light, grille-free minimalist front end.
- Classic prompts me chrome, wire spokes, patina, golden hour.
- Detail shots me LED array, carbon fiber, badge/fender junction.

## 1. Supercar & exotic
1. **Mountain road** — `A sleek Italian supercar on a winding mountain road, low aggressive stance, aerodynamic body catching dramatic light, mountain landscape behind, motion blur on the road surface suggesting speed, warm afternoon light on the car's curves, automotive photography, power and beauty combined, cinematic composition`
2. **Rain / night city** — `An exotic supercar parked on a wet city street at night, every curve reflected in the wet pavement, neon lights creating colored reflections on the car's dark paint, rain droplets on the hood surface, dramatic moody atmosphere, automotive editorial photography, luxury meets urban grit`
3. **Headlight detail** — `Extreme close-up of a supercar's headlight design, intricate LED array visible, carbon fiber surrounds, aerodynamic sculpting where the light meets the fender, aggressive design language, precision engineering visible in every detail, automotive detail photography, design excellence at microscopic scale`

## 2. Classic & vintage
4. **1960s muscle car** — `A classic 1960s American muscle car on an empty desert highway, deep metallic paint reflecting the sunset, chrome bumpers and trim catching golden light, wide stance on period-correct wheels, long hood and short deck proportions, American muscle car culture, vintage automotive photography, power and freedom`
5. **1950s European sports car** — `A classic 1950s European sports car parked in front of a Mediterranean villa, open-top two-seater, wire spoke wheels, long hood with leather strap, cream paint with red interior visible, warm afternoon light, old money elegance, vintage automotive photography, timeless style and grace`
6. **Barn find** — `A dusty classic car being discovered in an old barn, cobwebs and hay surrounding the vehicle, original patina and surface dust, sunlight streaming through gaps in the barn boards illuminating the car, excitement of discovery, automotive archaeology, the car preserved in time, narrative automotive photography`

## 3. Action / motorsport
7. **Drift** — `A sports car mid-drift around a corner, rear tires smoking and throwing up a cloud of tire smoke, car at extreme angle, driver counter-steering visible through window, dramatic motion, track or mountain road setting, motorsport action photography, frozen action with implied speed and skill`
8. **Rolling shot** — `Automotive rolling shot, car sharp and in focus while the background is blurred with motion, emphasizing speed, low camera angle keeping pace with the car, wheels showing motion blur, road surface streaking, the car appearing to fly over the road, automotive action photography, speed and motion captured`
9. **Night highway** — `A performance car on a highway at night, taillights glowing red, ambient city lights in the background creating bokeh, long exposure light trails from other traffic, the car captured sharp mid-motion, night automotive photography, urban night driving, the romance of night driving, moody and cinematic`

## 4. Concept & futuristic
10. **Concept car** — `A futuristic concept car with flowing organic lines, electric drive with no visible exhaust, integrated LED light strips along the body, transparent panoramic canopy instead of traditional windshield, hovering slightly above a reflective surface in a design studio, automotive concept art, the future of transportation design`
11. **Racing cockpit** — `Inside view of a racing car cockpit, driver's perspective through the helmet visor, steering wheel with multiple buttons and displays, the track visible through the narrow windscreen, blur of speed on the sides, intense focus and concentration implied, motorsport photography, the driver's experience at speed`
12. **Cyberpunk vehicle** — `A cyberpunk-styled vehicle with angular aggressive design, integrated neon light strips in cyan and magenta, autonomous driving visible through the transparent dash, parked in a rain-soaked futuristic city street, neon reflections on the car's surface, science fiction vehicle design, technology meets automotive art`

## 5. Off-road & adventure
13. **Desert trail rig** — `A heavily modified off-road truck climbing a rocky desert trail, oversized all-terrain tires kicking up dust, roof rack loaded with recovery gear, golden-hour light raking across the rock formations, dust cloud trailing behind, adventure photography, rugged capability on display`
14. **River crossing** — `An off-road SUV fording a shallow river crossing in dense forest, water splashing up around the wheel arches, dappled sunlight through the canopy, mud-splattered body panels, mist rising off the water, expedition photography, nature and machine in motion`
15. **Snow expedition** — `A rugged 4x4 parked on a snow-covered mountain pass at dawn, breath of exhaust visible in the cold air, snow chains on the tires, dramatic alpine peaks in the background, soft blue morning light, expedition vehicle photography, isolation and capability`

## 6. Electric & performance
16. **EV hypercar launch** — `A sleek electric hypercar launching off the line on a race track, blurred background from acceleration, glowing underbody light strip, minimalist aerodynamic bodywork with no exhaust visible, dramatic side lighting, electric performance photography, silent power made visible`
17. **Charging at night** — `A modern electric sedan charging at a sleek charging station at night, ambient blue light from the charging port, city skyline reflected in the paint, wet pavement, ambient neon signage nearby, clean minimalist automotive photography, the quiet future of driving`
18. **Track day** — `A track-focused performance car mid-corner on a race circuit, visible tire smoke from the rear wheels, aggressive aerodynamic wing, driver visible through the windshield in a racing helmet, motion-tracked panning blur on the background, motorsport photography, the edge of grip`

## Generator routing
- **Free, quickest:** paste any prompt into `https://zsky.ai/create`. Free tier = unlimited HD, small "MADE WITH / zsky.ai" watermark plate.
- **Local, no watermark:** use `comfyui` skill. SD 1.5 checkpoint (`COMFYUI_DOWNLOAD_MODELS=1 bash setup.sh`) is installed at `ComfyUI/models/checkpoints/v1-5-pruned-emaonly.safetensors`; CPU-only ~3 min per 512px image. Good for a few stills; fine mechanical detail needs a stronger model.
- **Video from a still:** `opensora` skill (local, CPU-only, model weights also need download). For editing existing car footage instead, use `car-reel-style`.
- **Posting pack:** `caption-and-hashtags`, `cover-thumbnail-brief`, `viral-hook-writer`.

## Honesty rules
- Prompts above are credited to the ZSky AI article (see `templates/ai-car-prompts.md`); they are examples, not guaranteed renders — model/checkpoint changes outcomes.
- Never copy the source watermark, another creator's handle, or branded logos into generated output.
- If a requested car brand is specific and the generator is not licensed for it, describe the form generically (e.g. "Italian supercar") instead of claiming a brand.
- No new pip/npm/apt package: prompt-only skill.
