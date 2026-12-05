"""Per-sentence Hinglish dub-script builder.

Why this exists (the "real dubbing nahi ho raha" bug):

The old flow sent each *whole utterance* to NLLB in one go.  A real utterance
is often 5-8 sentences ("Go on, sweetheart. Strip. Put on your new jeans.
Gotta check if you're hiding anything..."), so:

* the whole-line phrase table in ``hinglish`` could never match, and
* NLLB translated everything at once into bookish, formal Hindi and
  sometimes dropped a clause, and
* ``hinglish.casualise`` -- the formal -> spoken rewrite -- was never
  called at all, so the formal text went straight to the voice.

This module translates **one sentence at a time** and runs every sentence
through the full Hinglish pass:

    fix ASR -> whole-sentence phrase -> mask slang/loanwords (they stay
    English: "bitch", "holy shit", "porn star", "compliment") -> model ->
    unmask -> casualise (formal Hindi -> spoken Hinglish)

The model itself is injected as ``translate_many`` so this logic is testable
without the 5 GB NLLB download.
"""

from __future__ import annotations

import re
from typing import Callable, Dict, List, Sequence

from . import hinglish

_SENTENCE_RE = re.compile(r"[^.!?…]+[.!?…]*\s*")


def split_sentences(text: str) -> List[str]:
    """Split an utterance into sentences, keeping their punctuation."""
    parts = [p.strip() for p in _SENTENCE_RE.findall(text or "") if p.strip()]
    return parts or ([text.strip()] if (text or "").strip() else [])


def translate_script(
    text: str,
    translate_many: Callable[[Sequence[str]], Sequence[str]],
) -> str:
    """Translate one utterance into a spoken-Hinglish dub script.

    ``translate_many`` receives the masked sentences that actually need the
    model and must return one translation per input, in order.
    """
    sentences = split_sentences(text)
    if not sentences:
        return ""

    final: List[str | None] = [None] * len(sentences)
    todo_texts: List[str] = []
    todo_slots: List[tuple[int, Dict[str, str]]] = []

    for i, sentence in enumerate(sentences):
        ready, handled = hinglish.rewrite(sentence)
        if handled:
            final[i] = ready
            continue
        masked, mapping = hinglish.mask(hinglish.fix_transcript(sentence))
        todo_texts.append(masked)
        todo_slots.append((i, mapping))

    if todo_texts:
        translated = list(translate_many(todo_texts))
        if len(translated) != len(todo_texts):
            raise ValueError(
                f"translator returned {len(translated)} lines for {len(todo_texts)} sentences"
            )
        for (i, mapping), hindi in zip(todo_slots, translated):
            final[i] = hinglish.casualise(hinglish.unmask(hindi, mapping))

    return " ".join(part for part in final if part)
