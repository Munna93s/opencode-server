"""Gemini-first translator — user ke plan wala translation hissa.

Pehle Gemini API se translate karo (poori script ek hi request me,
user ke example wali boli hui Hinglish style me). Key na ho ya Gemini
fail ho jaye (quota/error), to purana NLLB translator apne aap chalega —
translation kabhi rukega nahi.

System prompt user ke apne example se bana hai (dekho
gemini-translate-prompt.md).
"""

import threading

from . import config
from .gemini_client import GeminiError, translate_lines

SYSTEM_PROMPT = """You are dubbing an English film into Hindi for Indian viewers. Translate each
line into the way a real Hindi dub actually sounds on screen: Roman-script
Hinglish, casual, short and full of attitude. This is NOT textbook translation.

RULES
1. Write in ROMAN script (Latin letters), never Devanagari.
2. Keep every line SHORT, about the same length and timing as the original.
   "Right now?" becomes "Abhi?" — never a long formal sentence.
3. Keep everyday English words and slang in ENGLISH, exactly as spoken:
   bitch, damn, holy shit, sweetheart, compliment, thanks, procedure,
   check, sir, porn star, Hollywood, Goddamn, dumb fuck.
   If the original line is already natural in English ("Damn, famous
   Hollywood porn star."), leave it almost as it is.
4. NEVER soften profanity or insults and never add polite filler. Translate
   the attitude, the threat and the sarcasm, not a safer version.
5. Use spoken, casual Hindi: "Haan" not "Ji haan", "Chalo" not "Chaliye",
   "Oye" for "Hey", "tum/tera" not "aap" unless the original is formal.
6. Keep "Yes, sir." and "Sorry, sir." exactly as they are.
7. One input line = one output line. Never merge, split or drop a line, even
   a fragment like "I..." or "What a...". Keep names, numbers and brands.
8. No quotes, no speaker labels, no explanation — only the spoken line.
9. Sound like a person talking, not a narrator reading. Contractions,
   sentence fragments and everyday rhythm are good.

EXAMPLES (follow this style exactly)

"Go on, sweetheart." -> "Chalo, sweetheart."
"Strip." -> "Kapde utaro."
"Right now?" -> "Abhi?"
"Yeah, right now." -> "Haan, abhi."
"Gotta check if you're hiding anything." ->
  "Check karna hai ki tum kuch chhupa toh nahi rahi."
"Don't act shy, bitch." -> "Sharmao mat, bitch."
"Damn, famous Hollywood porn star." ->
  "Damn, famous Hollywood porn star."
"Couldn't just stay a rich man's wife, huh?" ->
  "Sirf ek ameer aadmi ki biwi ban kar nahi reh sakti thi, huh?"
"Thanks for the compliment." -> "Compliment ke liye thanks."
"You're not so bad yourself if you drop 30 pounds." ->
  "Tum bhi itne bure nahi ho, bas 30 pound kam kar lo."
"Hey, you dumb fuck!" -> "Oye, dumb fuck!"
"Follow the procedure!" -> "Procedure follow kar!"
"Sorry, sir." -> "Sorry, sir."
"I didn't mean nothing." -> "Mera woh matlab nahi tha."
"Hey, hold up." -> "Oye, ruko."
"I..." -> "Main..."
"What are you standing around for?" ->
  "Yahan khadi kya dekh rahi ho?"
"Yes, sir." -> "Yes, sir."
"Holy shit." -> "Holy shit."
"Isn't that the porn I made back in the day?" ->
  "Kya yeh wahi porn nahi hai jo maine pehle banaya tha?"
"Goddamn bitch." -> "Goddamn bitch."
"""


class _AnyToHindi:
    """Permissive language-pair guard — bina NLLB model load kiye.

    `engine._resolve_source_language` sirf ek guard chalata hai:
    `(source, "hin") in pairs`. Gemini kisi bhi detected language se Hindi
    translate kar sakta hai, isliye yahan har source ko allow karte hain —
    warna guard ke liye NLLB ka 2.4 GB model load karna padta.
    """

    def __contains__(self, pair):
        try:
            source, target = pair
        except (TypeError, ValueError):
            return False
        return target == "hin" and source != "hin"

    def __iter__(self):
        return iter(())

    def __len__(self):
        return 0


class GeminiFirstTranslator:
    """Gemini pehle, NLLB fallback — dono ek hi interface par."""

    def __init__(self, fallback_factory):
        self._fallback_factory = fallback_factory
        self._fallback = None
        self._lock = threading.Lock()
        self.model_name = None

    def load_model(self, model_name):
        # NLLB wale interface ke liye; asal NLLB model sirf fallback
        # zarurat padne par load hoga.
        self.model_name = model_name

    def get_language_pairs(self):
        """open_dubbing ka language-pair guard — Gemini ke liye permissive."""
        return _AnyToHindi()

    def _get_fallback(self):
        if self._fallback is None:
            with self._lock:
                if self._fallback is None:
                    self._fallback = self._fallback_factory()
        return self._fallback

    def translate_utterances(
        self, *, utterance_metadata, source_language, target_language
    ):
        if config.GEMINI_API_KEY:
            try:
                originals = [item.get("text", "") for item in utterance_metadata]
                translated = translate_lines(
                    originals,
                    api_key=config.GEMINI_API_KEY,
                    model=config.GEMINI_TRANSLATE_MODEL,
                    system_prompt=SYSTEM_PROMPT,
                )
                return [
                    {**item, "text": original, "translated_text": hindi}
                    for item, original, hindi in zip(
                        utterance_metadata, originals, translated
                    )
                ]
            except GeminiError:
                pass  # neeche NLLB fallback chalega

        return self._get_fallback().translate_utterances(
            utterance_metadata=utterance_metadata,
            source_language=source_language,
            target_language=target_language,
        )
