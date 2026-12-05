"""Strong / adult language handling for English -> Hindi dubbing.

NLLB is a *safe* translation model: it tends to soften or drop profanity
("fuck you" -> "बकवास करो").  For dubbing that is wrong -- the dub must carry
the same intensity as the original.

Two passes fix that:

1. **Whole-line idioms** ("shut the fuck up", "what the hell") are translated
   straight from a hand-written table.  No model, no chance of softening.
2. **Everything else** is word-masked: every strong English word is swapped for
   a neutral token (`XPROF1X`) in the *same* grammatical slot, the sentence is
   translated normally, then the Hindi equivalent is put back in that slot.
   The model never sees the word, so it cannot soften or drop it.

The result is honest, uncensored Hindi.  Word-slotted swears can read a little
stiff, which is exactly why the UI lets every line be edited before re-render.
"""

import re
from typing import Dict, List, Optional, Tuple

# --------------------------------------------------------------------------
# 1. Whole-line idioms (checked against the normalised sentence)
# --------------------------------------------------------------------------

IDIOMS: Dict[str, str] = {
    "fuck you": "भाड़ में जाओ",
    "fuck u": "भाड़ में जाओ",
    "fuck off": "भाड़ में जाओ",
    "fuck yourself": "भाड़ में जाओ",
    "go fuck yourself": "जाकर भाड़ में गिरो",
    "shut the fuck up": "चुप कर साले",
    "shut the hell up": "चुप कर साले",
    "shut up": "चुप रहो",
    "get the fuck out": "निकल भाड़ में",
    "get the fuck out of here": "यहाँ से निकल भाड़ में",
    "get the hell out of here": "यहाँ से निकल भाड़ में",
    "what the fuck": "क्या बकवास है",
    "what the hell": "क्या बकवास है",
    "what the fuck is this": "ये क्या बकवास है",
    "holy shit": "हे भगवान",
    "holy crap": "हे भगवान",
    "i don't give a shit": "मुझे कोई फर्क नहीं पड़ता",
    "i don't give a fuck": "मुझे कोई फर्क नहीं पड़ता",
    "i dont give a shit": "मुझे कोई फर्क नहीं पड़ता",
    "i don't give a shit anymore": "अब मुझे कोई फर्क नहीं पड़ता",
    "i dont give a shit anymore": "अब मुझे कोई फर्क नहीं पड़ता",
    "i don't give a fuck anymore": "अब मुझे कोई फर्क नहीं पड़ता",
    "who the fuck are you": "तुम कौन हो भाड़ में",
    "son of a bitch": "कुतिया के बच्चे",
    "you son of a bitch": "तुम कुतिया के बच्चे",
    "screw you": "भाड़ में जाओ",
    "damn it": "लानत है",
    "god damn it": "लानत है",
    "goddamn it": "लानत है",
    "oh my god": "हे भगवान",
    "oh shit": "हे भगवान",
}


def normalise(text: str) -> str:
    """Lowercase, strip punctuation and collapse spaces (for idiom matching)."""
    cleaned = re.sub(r"[^a-z0-9' ]+", " ", (text or "").lower())
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def idiom_translation(script: str) -> Optional[str]:
    """Whole line, or every comma-separated clause, is a known idiom?"""
    direct = IDIOMS.get(normalise(script))
    if direct:
        return direct

    clauses = [c for c in re.split(r"[,;!?]+", script or "") if normalise(c)]
    if len(clauses) < 2:
        return None
    parts = [IDIOMS.get(normalise(c)) for c in clauses]
    if all(parts):
        return ", ".join(parts)
    return None


# --------------------------------------------------------------------------
# 2. Word-level terms -> Hindi replacement (same slot after translation)
# --------------------------------------------------------------------------

TERMS: List[Tuple[List[str], int, str]] = [
    (["motherfuckers", "motherfucker", "motherfuckin"], 5, "हरामज़ादे"),
    (["cunt", "cunts"], 5, "चूत"),
    (["whore", "whores", "slut", "sluts"], 5, "रंडी"),
    (["rape", "raped", "raping", "rapist", "rapists"], 5, "बलात्कार"),
    (["bullshit"], 4, "बकवास"),
    (["assholes", "asshole", "arsehole", "arseholes"], 4, "कमीने"),
    (["bastards", "bastard"], 4, "हरामी"),
    (["bitches", "bitch"], 4, "कुतिया"),
    (["fuckers", "fucker"], 4, "कमीने"),
    (["fucking"], 4, "साला"),
    (["fucked"], 4, "बर्बाद"),
    (["fuck"], 4, "भाड़ में"),
    (["pussy"], 4, "चूत"),
    (["dicks", "dick", "cocks", "cock"], 4, "लंड"),
    (["blowjobs", "blowjob", "blow job"], 4, "मुँह में लेना"),
    (["cum", "cumming"], 4, "वीर्य"),
    (["shits", "shitting", "shit"], 3, "बकवास"),
    (["shitty"], 3, "घटिया"),
    (["orgasms", "orgasm"], 3, "चरम"),
    (["horny"], 3, "कामुक"),
    (["masturbating", "masturbate", "masturbation"], 3, "हस्तमैथुन"),
    (["pornography", "porno", "porn"], 3, "पोर्न"),
    (["prostitutes", "prostitute"], 3, "वेश्या"),
    (["breasts", "boobs", "tits"], 3, "स्तन"),
    (["nipples", "nipple"], 3, "निप्पल"),
    (["penis"], 3, "लिंग"),
    (["vagina"], 3, "योनि"),
    (["screwed"], 3, "फंस गए"),
    (["pissing", "pissed", "piss"], 2, "पेशाब"),
    (["damned", "damn", "dammit"], 2, "लानत"),
    (["idiot", "idiots", "moron", "morons", "imbecile", "imbeciles"], 2, "बेवकूफ"),
    (["stupid"], 2, "बेवकूफ"),
    (["sex", "sexual"], 2, "सेक्स"),
    (["naked", "nude"], 2, "नंगा"),
    (["condoms", "condom"], 2, "कंडोम"),
    (["virginity", "virgin"], 2, "कुँवारी"),
    (["seduction", "seduced", "seduce"], 2, "बहकाना"),
    (["moans", "moaning", "moan"], 2, "कराहना"),
]

# Longest word first ("motherfuckers" before "fuck").
_ORDERED: List[Tuple[str, int, str]] = sorted(
    ((pattern, intensity, hindi) for patterns, intensity, hindi in TERMS for pattern in patterns),
    key=lambda item: -len(item[0]),
)

_HINDI_BY_WORD: Dict[str, str] = {p: h for p, _i, h in _ORDERED}

# One alternation, word-bounded, longest first.
_PATTERN = re.compile(
    r"\b(" + "|".join(re.escape(p) for p, _i, _h in _ORDERED) + r")\b",
    re.IGNORECASE,
)

TOKEN = "XPROF{0}X"
_TOKEN_RE = re.compile(r"X\s*PROF\s*(\d+)\s*X", re.IGNORECASE)


def protect(script: str) -> Tuple[str, Dict[str, str], Optional[str]]:
    """Mask strong words with neutral tokens.

    Returns ``(protected_text, token_to_hindi, direct_hindi)``.  ``direct_hindi``
    is set when the whole line is a known idiom: the caller must use it as the
    translation and skip the model for that line.
    """
    direct = idiom_translation(script)
    if direct:
        return script, {}, direct

    mapping: Dict[str, str] = {}
    counter = {"n": 0}

    def replacer(match: re.Match) -> str:
        counter["n"] += 1
        token = TOKEN.format(counter["n"])
        key = match.group(0).lower()
        mapping[token] = _HINDI_BY_WORD.get(key, match.group(0))
        return token

    protected = _PATTERN.sub(replacer, script)
    return re.sub(r"\s{2,}", " ", protected).strip(), mapping, None


def restore(translated: str, mapping: Dict[str, str]) -> str:
    """Put the Hindi equivalents back in place of the tokens."""
    if not mapping:
        return translated

    def replacer(match: re.Match) -> str:
        key = TOKEN.format(match.group(1))
        return mapping.get(key, match.group(0))

    out = _TOKEN_RE.sub(replacer, translated)

    # The model sometimes mangles a token. Fill any leftovers in order so no
    # machine token ever reaches the voice.
    leftovers = [
        value
        for key, value in sorted(
            mapping.items(), key=lambda kv: int(re.search(r"\d+", kv[0]).group())
        )
    ]
    for hindi in leftovers:
        out = re.sub(r"X\s*PROF\s*\d+\s*X", hindi, out, count=1, flags=re.IGNORECASE)

    # Remove any token debris the model added around the replacement.
    out = re.sub(r"\bX?PROF\d*X?\b", "", out, flags=re.IGNORECASE)
    return re.sub(r"\s{2,}", " ", out).strip()


STRONG_HINDI = [
    "हरामज़ादे", "कुतिया", "भाड़", "चोद", "रंडी", "चूत", "लंड",
    "कमीने", "हरामी", "बलात्कार", "बकवास", "लानत", "साला",
]


def needs_review(source_text: str, hindi_text: str) -> bool:
    """True when the original was strong but the Hindi came out bland."""
    lowered = normalise(source_text)
    had_strong = any(
        intensity >= 4 and re.search(rf"\b{re.escape(pattern)}\b", lowered)
        for pattern, intensity, _hindi in _ORDERED
    )
    if not had_strong:
        return False
    if any(word in (hindi_text or "") for word in STRONG_HINDI):
        return False
    # Hinglish style: the strong word is kept in English on purpose
    # ("bitch" stays "bitch", "holy shit" stays "holy shit"). That is a
    # real dub, not a softened one, so it does not need review.
    dubbed_lower = (hindi_text or "").lower()
    return not any(
        intensity >= 4 and re.search(rf"\b{re.escape(pattern)}\b", dubbed_lower)
        for pattern, intensity, _hindi in _ORDERED
    )
