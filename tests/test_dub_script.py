"""Dub-script test on the user's own reference example.

Run:  python3 tests/test_dub_script.py

No models needed: a fake translator stands in for NLLB and returns the
*bookish* Hindi NLLB typically produces (tokens ZQXn kept in place, exactly
like the real model does). The test proves the pipeline around the model --
per-sentence split, phrases, slang/loanword masking, casualise -- turns
that into the spoken Hinglish dub the user asked for:

    "Don't act shy, bitch."        -> "शरमाओ मत, bitch।"
    "Thanks for the compliment."   -> "compliment के लिए thanks।"
    "Holy shit."                   -> "Holy shit."   (kept English)
    "Yes, sir."                    -> "Yes, sir."    (kept English)
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.dub_script import split_sentences, translate_script

# Masked sentence (as the model sees it) -> bookish Hindi the model returns.
FAKE_NLLB = {
    "Go on, ZQX1.": "आगे बढ़ो, ZQX1।",
    "Strip.": "कपड़े उतारें।",
    "Put on your new ZQX1.": "अपनी नई ZQX1 पहनें।",
    "ZQX1 for the ZQX2.": "ZQX2 के लिए ZQX1।",
    "Don't act shy, ZQX1.": "शर्मिंदा मत हो, ZQX1।",
    "You gonna take off those ZQX1 or what?": "तुम वे ZQX1 उतारोगी या नहीं?",
    # "check" is a loanword, so the model sees it masked as ZQX1.
    "How am I supposed to ZQX1 inside?": "मैं अंदर कैसे ZQX1 करूँ?",
}


def fake_translate_many(sentences):
    return [FAKE_NLLB[s] for s in sentences]


def check(source, expected):
    got = translate_script(source, fake_translate_many)
    assert got == expected, f"\n  source:   {source}\n  expected: {expected}\n  got:      {got}"
    print(f"OK  {source!r} -> {got!r}")


def main():
    # Sentence splitting: one long utterance -> its sentences, nothing lost.
    long_line = "Go on, sweetheart. Strip. Put on your new jeans."
    assert split_sentences(long_line) == [
        "Go on, sweetheart.",
        "Strip.",
        "Put on your new jeans.",
    ]

    check("Go on, sweetheart.", "आगे बढ़ो, sweetheart।")
    check("Strip.", "कपड़े उतारो।")
    check("Put on your new jeans.", "अपनी नई jeans पहनो।")
    check("Thanks for the compliment.", "compliment के लिए thanks।")
    check("Don't act shy, bitch.", "शरमाओ मत, bitch।")
    check("Holy shit.", "Holy shit.")
    check("Yes, sir.", "Yes, sir.")
    check("Right now?", "अभी?")
    check("Follow the procedure!", "Procedure follow कर!")
    check(
        "You gonna take off those panties or what?",
        "तुम वे panties उतारोगी या नहीं?",
    )
    check("How am I supposed to check inside?", "मैं अंदर कैसे check करूँ?")

    # The whole multi-sentence utterance, end to end.
    check(long_line, "आगे बढ़ो, sweetheart। कपड़े उतारो। अपनी नई jeans पहनो।")

    print("\nAll dub-script checks passed.")


if __name__ == "__main__":
    main()
