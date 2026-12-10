# Dastan — Voice Delivery Design (saved 10 Dec 2026)

Rule source: `docs/dastan-ep1-memory.md` (Hinglish voice, numbers in Hinglish words,
sample pehle approval, phir full VO).

## Engine choice

| Engine | Status | Verdict |
|---|---|---|
| Gemini TTS (`gemini-3.8-flash-tts`) | key present, works | **Primary.** Natural Indian Hinglish, style prompt se delivery control, no per-voice paywall |
| ElevenLabs `eleven_multilingual_v2` / `eleven_v3` | free tier, 8.4k chars left | Fallback only. Hindi library voices = paid plan (402). Free me sirf English premade voices, accent foreign lagta hai |
| Edge TTS (Madhur) | installed | Sirf backup; pehle reject ho chuka hai |

## Delivery design (yehi "real feel" deta hai)

1. **Ek line = ek generation.** Poora script ek baar me nahi. Har beat alag generate karo,
   taaki delivery us beat ke mood ke hisaab se ho (hook = slow + low, list = crisp,
   tease = whisper-close).
2. **Style prompt har generation ke saath** (Gemini me yehi acting hai):
   "You are a Hinglish documentary narrator for an Indian audience. Male, deep and warm,
   natural Indian Hinglish accent. Slow and intimate, like telling a secret.
   Pause at ellipses. Do not sound like a news reader or an ad."
3. **Punctuation = pauses.** `...` = 300-450ms, `—` = 150ms, full stop = 250ms.
   Hook ke baad ek extra 400ms silence.
4. **Numbers Hinglish words me likho:** "unnis sau chhabbis", "ek aana, do aana",
   "paanch log". Kabhi digits nahi.
5. **English words Roman me**, Hindi words bhi Roman me (Hinglish). Devanagari nahi.
6. **Pace target: 2.4-2.8 words/second.** Isse tez = sunne me rush, isse dheema = boring.
7. **Post chain (ffmpeg, har clip pe):**
   `highpass=f=75, acompressor=threshold=-18dB:ratio=2.5:attack=8:release=180,
   loudnorm=I=-16:TP=-1.5:LRA=9, afade=t=in:st=0:d=0.08`
   Phir assembly me: line gaps 250-400ms, music bed -22 dB, SFX -18 dB.
8. **QA:** Gemini ASR se har clip transcribe karke check karo — koi word skip/extra nahi,
   number sahi bola gaya. Duration/word-count check bhi.

## Voice candidates (tested 10 Dec 2026)

| # | Engine | Voice | Length (same 40-word line) | Note |
|---|---|---|---|---|
| 1 | Gemini | Charon | 15.3s (2.6 w/s) | balanced, deep, natural Indian accent — **approved by user** |
| 2 | Gemini | Orus | 38.6s (1.0 w/s) | bahut slow/heavy, long-form ke liye |
| 3 | ElevenLabs | George (v3 + [sighs]) | 13.4s | storyteller, accent English |
| 4 | ElevenLabs | Brian | 11.7s (3.4 w/s) | deep, fast, accent English |
| 5 | Edge TTS | hi-IN-Madhur | 17.2s (2.3 w/s) | desi texture, flat delivery |
| 6 | Gemini | Puck | 30.7s (1.3 w/s) | young/casual, slow |

Samples local: `/tmp/opencode/dastan/voice/` (repo me media nahi).

## ElevenLabs "Bunty" — milta hai, par paid

User ne "Bunty jaisi accent" maangi. ElevenLabs shared library me Bunty family exist karti hai
(all `language=hi`, male): Bunty - Explainer, Bunty - Emotional Drama Hero, Bunty - Angry Young
Man, Bunty - Expressive & Versatile Actor, Bunty - Fun Podcast Host, Bunty - Shaky male tone.

Free plan API response for every one of them:

```
402 payment_required: "Free users cannot use library voices via the API.
Please upgrade your subscription to use this voice."
```

Same for Hindi library voices (Ahmed, Guru, Niraj, Viraj) and for Voice Design
(`feature_not_available: Creating a voice through the API is only available on a paid plan`).

Unlock: **ElevenLabs Starter $5/mo (~Rs 450)** -> Bunty voices + voice design + Hindi library.
Swap karna sasta hai: script same rehta hai, sirf VO regenerate hota hai (~10 min).

Free alternatives agar paid nahi lena: Gemini Charon (approved), Edge Madhur, ya local
Chatterbox (Hindi, emotion control, CPU pe slow ~30-60 min per episode).


## Generation snippets

Gemini (PCM 24kHz mono -> WAV):

```python
body = {"contents":[{"parts":[{"text": STYLE + "\n\nRead exactly this, nothing else:\n" + LINE}]}],
        "generationConfig":{"responseModalities":["AUDIO"],
        "speechConfig":{"voiceConfig":{"prebuiltVoiceConfig":{"voiceName":"Charon"}}}}}
# POST https://generativelanguage.googleapis.com/v1beta/models/gemini-3.8-flash-tts:generateContent
# response: candidates[0].content.parts[0].inlineData.data (base64 PCM)
```

ElevenLabs (premade voice only on free tier):

```bash
curl -s -X POST "https://api.elevenlabs.io/v1/text-to-speech/<voice_id>" \
 -H "xi-api-key: $ELEVENLABS_API_KEY" -H "Content-Type: application/json" \
 -d '{"text":"...","model_id":"eleven_multilingual_v2","voice_settings":
     {"stability":0.38,"similarity_boost":0.8,"style":0.3,"use_speaker_boost":true,"speed":0.95}}' \
 -o out.mp3
```

## Status

- [x] Engine + voice samples generated and served
- [ ] User voice pick (1/2/3/4)
- [ ] Full EP1 Part 1 VO with per-beat delivery
