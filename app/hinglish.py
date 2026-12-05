"""Natural Hinglish rewriting for English -> Hindi dubbing.

NLLB on its own writes *textbook* Hindi.  For a dub that sounds like the Hindi
people actually speak (and like the reference dub the user compared against):

    "Go on, sweetheart."         -> "चलो, प्रिय."            (wrong register)
    "Thanks for the compliment." -> "बधाई के लिए धन्यवाद."   (wrong word)
    "Don't act shy, bitch."      -> "शर्मिंदा मत हो, कुतिया." (too formal, too tame)

we want::

    "चलो, sweetheart."
    "compliment के लिए thanks."
    "शरमाओ मत, bitch."

Five mechanisms, no model, no API:

1. ``ASR_FIXES``  repair mis-heard words that NLLB then translates literally
   ("new gents" -> "new jeans").
2. ``PHRASES``    whole-sentence colloquial translations for lines NLLB gets
   bookish ("hold up" -> "रुको", "I didn't mean nothing" -> "मेरा वो मतलब नहीं था").
3. ``LOANWORDS``  everyday English words are masked before translation and put
   back as English, so the dub is code-mixed the way Hinglish really is.
4. ``SLANG``      profanity is masked and restored as the *original English*
   word: "bitch" stays "bitch" instead of becoming "कुतिया".
5. ``CASUAL``     ordered regex rules turn formal Hindi into spoken Hindi
   (प्रिय -> स्वीटहार्ट, क्षमा करें -> सॉरी, आप -> तुम, "करना होगा" -> "करना है").

Sentences are translated one by one (see ``engine.HindiTranslator``), which also
stops NLLB from silently dropping a clause inside a long line.
"""

import re
from typing import Dict, List, Sequence, Tuple

# --------------------------------------------------------------------------
# 1. Mis-heard words (Whisper) that NLLB would translate literally
# --------------------------------------------------------------------------

ASR_FIXES: Dict[str, str] = {
    "gents": "jeans",
    "jents": "jeans",
    "jean": "jeans",
}


def fix_transcript(text: str) -> str:
    for wrong, right in ASR_FIXES.items():
        text = re.sub(rf"\b{re.escape(wrong)}\b", right, text, flags=re.IGNORECASE)
    return text


# --------------------------------------------------------------------------
# 2. Whole-sentence colloquial lines (matched on the normalised sentence)
# --------------------------------------------------------------------------

PHRASES: Dict[str, str] = {
    "hold up": "रुको",
    "hold on": "रुको",
    "halt": "रुको",
    "wait": "रुको",
    "wait a minute": "एक मिनट रुको",
    "wait a second": "एक सेकंड रुको",
    "keep up": "साथ चलो",
    "come on": "चलो",
    "go on": "चलो",
    "let's go": "चलो",
    "get in here": "अंदर आओ",
    "get in": "अंदर आओ",
    "stay right there": "वहीं रुको",
    "stay there": "वहीं रुको",
    "don't move": "हिलना मत",
    "dont move": "हिलना मत",
    "don't act shy": "शरमाओ मत",
    "dont act shy": "शरमाओ मत",
    "shut up": "चुप रहो",
    "calm down": "शांत हो जाओ",
    "take it easy": "आराम करो",
    "watch out": "ध्यान से",
    "right now": "अभी",
    "not bad": "बुरा नहीं है",
    "i didn't mean nothing": "मेरा वो मतलब नहीं था",
    "i didnt mean nothing": "मेरा वो मतलब नहीं था",
    "i didn't mean anything": "मेरा वो मतलब नहीं था",
    "i didnt mean anything": "मेरा वो मतलब नहीं था",
    # In a real dub these stay English -- the reference dub keeps
    # "Sorry, sir." and "Yes, sir." exactly as they are.
    "sorry": "Sorry",
    "sorry sir": "Sorry, sir",
    "yes sir": "Yes, sir",
    "yes, sir": "Yes, sir",
    "thank you": "थैंक्स",
    "thanks": "थैंक्स",
    "hey": "ओये",
    "hey you": "ओये तुम",
    "follow the procedure": "Procedure follow कर",
    "what are you standing around for": "यहाँ खड़ी क्या देख रही हो",
    "what are you waiting for": "किसका इंतज़ार कर रही हो",
}


def _normalise(text: str) -> str:
    cleaned = re.sub(r"[^a-z0-9' ]+", " ", (text or "").lower())
    return re.sub(r"\s+", " ", cleaned).strip()


def phrase_translation(sentence: str) -> str | None:
    key = _normalise(sentence)
    if not key:
        return None
    return PHRASES.get(key)


# --------------------------------------------------------------------------
# 3 + 4. English kept as English (Hinglish loanwords) and English slang
# --------------------------------------------------------------------------

# Everyday English that Hindi speakers use verbatim. Kept in Latin script so the
# dub is code-mixed instead of textbook.
LOANWORDS: Sequence[str] = (
    # discourse / politeness
    "okay", "ok", "please", "thanks", "thank you", "sorry", "sir", "madam",
    "hello", "hi", "bye", "yes", "no", "yeah",
    # everyday nouns that Hinglish keeps
    "check", "checking", "checked", "compliment", "compliments", "procedure",
    "report", "police", "boss", "time", "problem", "tension", "plan", "ticket",
    "phone", "mobile", "video", "photo", "hotel", "office", "school", "college",
    "doctor", "hospital", "car", "bus", "train", "jeans", "panties", "porn",
    "porn star", "hollywood", "money", "cash", "friend", "girlfriend",
    "boyfriend", "baby", "sweetheart", "darling", "guy", "guys", "dude",
    "buddy", "line", "block", "pound", "pounds", "minute", "second",
)

# Profanity is restored as the *original English* word (lower-cased), because a
# Hindi dub keeps "bitch", "dumb fuck" and "goddamn" in English.
SLANG: Sequence[str] = (
    "dumb fuck", "dumbfuck", "dumb ass", "dumbass", "son of a bitch",
    "holy shit", "holy crap", "holy fuck", "god damn", "goddamn", "god damnit",
    "motherfucker", "motherfuckers", "motherfucking", "clusterfuck",
    "bullshit", "asshole", "assholes", "arsehole", "bastard", "bastards",
    "bitch", "bitches", "whore", "whores", "slut", "sluts", "cunt", "cunts",
    "prick", "pricks", "dickhead", "dickheads", "fuck", "fucks", "fucked",
    "fucking", "fucker", "fuckers", "fuckface", "shit", "shits", "shitty",
    "shitting", "piss", "pissed", "pissing", "damn", "damned", "dammit",
)

_SLANG_SET = {word.lower() for word in SLANG}

# Proper nouns that must keep their capital when restored.
_KEEP_CASE = {"hollywood"}

_ALL_MASKS: List[Tuple[str, bool]] = (
    [(word, True) for word in SLANG] + [(word, False) for word in LOANWORDS]
)

# Longest phrase first, so "porn star" wins over "star"/"porn" and
# "dumb fuck" over "fuck".
_ORDERED = sorted(_ALL_MASKS, key=lambda item: -len(item[0]))
_MASK_RE = re.compile(
    r"(?<![\w-])(" + "|".join(re.escape(word) for word, _s in _ORDERED) + r")(?![\w-])",
    re.IGNORECASE,
)
_TOKEN_RE = re.compile(r"ZQX(\d+)", re.IGNORECASE)
_DEVANAGARI = re.compile(r"[\u0900-\u097f]")


def mask(text: str) -> Tuple[str, Dict[str, str]]:
    """Swap loanwords/slang for short tokens the translator leaves alone."""
    mapping: Dict[str, str] = {}

    def replacer(match: re.Match) -> str:
        token = f"ZQX{len(mapping) + 1}"
        original = match.group(0)
        # Slang and everyday loanwords come back lower-cased: the model may
        # move them mid-sentence ("Thanks for the compliment." is reordered
        # to "compliment ke liye thanks"), where a capital looks wrong.
        # Only real proper nouns keep their capital.
        mapping[token] = (
            original if original.lower() in _KEEP_CASE else original.lower()
        )
        return token

    return _MASK_RE.sub(replacer, text), mapping


def unmask(text: str, mapping: Dict[str, str]) -> str:
    """Put the English words back, even if the model mangled a token."""
    if not mapping:
        return text

    used: set[str] = set()

    def replacer(match: re.Match) -> str:
        token = f"ZQX{match.group(1)}"
        if token in mapping:
            used.add(token)
            return mapping[token]
        return ""

    out = _TOKEN_RE.sub(replacer, text)

    # The model occasionally swallows a token. Keep the word rather than lose
    # the slang: append whatever was not restored.
    missing = [value for token, value in mapping.items() if token not in used]
    if missing:
        tail = ", ".join(dict.fromkeys(missing))
        out = out.rstrip(" .।") + (", " if not out.rstrip().endswith((",", "!")) else " ") + tail
        if not re.search(r"[.!?।]$", out):
            out += "."

    out = re.sub(r"\s{2,}", " ", out).strip()
    return re.sub(r"\s+([,.!?।])", r"\1", out)


# --------------------------------------------------------------------------
# 5. Formal Hindi -> spoken Hindi / Hinglish
# --------------------------------------------------------------------------

CASUAL_RULES: List[Tuple[str, str]] = [
    # vocabulary: bookish -> everyday
    (r"बधाई के लिए धन्यवाद", "compliment के लिए thanks"),
    (r"धन्यवाद", "थैंक्स"),
    (r"क्षमा करें", "सॉरी"),
    (r"माफ करें", "सॉरी"),
    (r"क्षमा", "सॉरी"),
    (r"प्रतीक्षा करें", "रुको"),
    (r"प्रतीक्षा करो", "रुको"),
    (r"प्रतीक्षा", "इंतज़ार"),
    (r"शर्मिंदा मत हो", "शरमाओ मत"),
    (r"शर्मिंदा", "शरम"),
    (r"प्रिये", "स्वीटहार्ट"),
    (r"प्रिय", "स्वीटहार्ट"),
    (r"सज्जनों", "जींस"),
    (r"जेंट्स", "जींस"),
    (r"प्रसिद्ध", "famous"),
    (r"हॉलीवुड", "Hollywood"),
    (r"पोर्न स्टार", "porn star"),
    (r"पंक्ति", "line"),
    (r"प्रक्रिया", "procedure"),
    (r"जाँच", "check"),
    (r"जांच", "check"),
    (r"परिणाम", "result"),
    # imperatives: polite/plural -> direct
    (r"पहनें", "पहनो"),
    (r"पहन लें", "पहन लो"),
    (r"उतारें", "उतारो"),
    (r"उतार दें", "उतार दो"),
    (r"बताएं", "बताओ"),
    (r"बताइए", "बताओ"),
    (r"देखिए", "देखो"),
    (r"सुनिए", "सुनो"),
    (r"रुकिए", "रुको"),
    (r"आइए", "आओ"),
    (r"जाइए", "जाओ"),
    (r"करें\b", "करो"),
    (r"कीजिए", "करो"),
    (r"दीजिए", "दो"),
    (r"लीजिए", "लो"),
    (r"का पालन करें", "follow करो"),
    (r"पालन करें", "follow करो"),
    (r"अनुसरण करें", "follow करो"),
    # tense: "have to" reads stiff in conversation
    (r"करना होगा", "करना है"),
    (r"जाना होगा", "जाना है"),
    (r"देना होगा", "देना है"),
    (r"लेना होगा", "लेना है"),
    (r"रहना होगा", "रहना है"),
    (r"होगा\b", "है"),
    # clause glue
    (r"यह ऐसा नहीं है कि", "ऐसा नहीं है कि"),
    (r"इस तरह से", "ऐसे"),
    (r"किस प्रकार", "कैसे"),
    # broken model output seen in real jobs
    (r"मैं कुछ भी नहीं मतलब था", "मेरा वो मतलब नहीं था"),
    (r"कुछ भी नहीं मतलब था", "वो मतलब नहीं था"),
    (r"इसका क्या मतलब है", "इसका मतलब क्या है"),
]

# "you" -> तुम, unless the speaker is being deliberately polite (sir/madam).
_POLITE_MARKERS = ("सर", "मैडम", "महोदय", "साहब")

CASUAL_PRONOUNS: List[Tuple[str, str]] = [
    (r"क्या आप", "क्या तुम"),
    (r"आपको", "तुम्हें"),
    (r"आपका", "तुम्हारा"),
    (r"आपकी", "तुम्हारी"),
    (r"आपके", "तुम्हारे"),
    (r"आपने", "तुमने"),
    (r"आप भी", "तुम भी"),
    (r"आप", "तुम"),
]

_RULES = [(re.compile(pattern), repl) for pattern, repl in CASUAL_RULES]
_PRONOUN_RULES = [(re.compile(pattern), repl) for pattern, repl in CASUAL_PRONOUNS]


def casualise(text: str) -> str:
    """Rewrite formal Hindi into spoken Hindi/Urdu."""
    if not text:
        return text
    out = text
    for pattern, repl in _RULES:
        out = pattern.sub(repl, out)

    if not any(marker in out for marker in _POLITE_MARKERS):
        for pattern, repl in _PRONOUN_RULES:
            out = pattern.sub(repl, out)
        # "तुम ... हैं" -> "तुम ... हो" only when तुम is actually present
        if "तुम" in out:
            out = re.sub(r"हैं\b", "हो", out)

    out = re.sub(r"\s{2,}", " ", out).strip()
    out = re.sub(r"\s+([,.!?।])", r"\1", out)
    return out


# --------------------------------------------------------------------------
# helpers used by the translator
# --------------------------------------------------------------------------


def has_words_left(masked: str) -> bool:
    """False when a sentence was fully masked (nothing for NLLB to translate)."""
    return bool(re.search(r"[A-Za-z\u0900-\u097f]", _TOKEN_RE.sub("", masked)))


def is_hindi(text: str) -> bool:
    return bool(_DEVANAGARI.search(text or ""))


def rewrite(sentence: str) -> Tuple[str, bool]:
    """Full pipeline for one sentence: returns ``(hindi, handled)``.

    ``handled`` means no model call is needed.
    """
    fixed = fix_transcript(sentence)
    direct = phrase_translation(fixed)
    if direct:
        # The phrase table stores bare text; keep the sentence's own
        # ending punctuation ("Right now?" -> "अभी?", not "अभी").
        ending = re.search(r"([.!?…]+)\s*$", fixed)
        if ending and not direct.endswith((".", "!", "?", "।")):
            direct += ending.group(1)
        return direct, True

    masked, mapping = mask(fixed)
    if not mapping:
        return sentence, False
    if not has_words_left(masked):
        # e.g. "famous Hollywood porn star." -> keep the English sentence
        return re.sub(r"\s{2,}", " ", fixed).strip(), True
    return masked, False
