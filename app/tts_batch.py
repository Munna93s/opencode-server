"""TTS ke liye scene grouping — shudh logic, koi I/O nahi (testable).

Gemini TTS ki do bandishein hain:
  * ek request me zyada se zyada 2 speakers, aur
  * roz ki requests ki limit bahut chhoti hai.

Isliye lines ko scene-jaisi groups me baanta jata hai — har group ek Gemini
request. Groups itne bade rakhe jaate hain ki ek 1–3 minute ka reel **ek hi
request** me ban jaye (default 3500 chars / 480 s). Gap par tabhi split hota
hai jab scene badal raha ho (default 8 s), warna reel ke chhote pauses
bewajah extra requests bana dete hain.

Side characters (bahut kam lines wale) groups me nahi jaate; unki lines alag
se fallback engine par banti hain taaki Gemini ka quota bache. Default 0 =
band, kyunki bina Chatterbox ke side characters Edge par jaate hain aur ek
scene me do bilkul alag awaazein aa jati hain.

Plan ke items:
  {"kind": "gemini_group", "indices": [...], "speakers": [...]}
  {"kind": "line", "index": i}          -> per-line engine (Chatterbox/Edge)
  {"kind": "skip", "index": i}          -> for_dubbing nahi / khaali text
"""

from collections import Counter


def plan_batches(
    utterances,
    *,
    gap_seconds: float = 8.0,
    max_chars: int = 3500,
    max_seconds: float = 480.0,
    minor_speaker_max_lines: int = 0,
    exclude_speakers=None,
    use_gemini: bool = True,
):
    """Har utterance index ko exactly ek plan item me rakho."""
    texts = [
        (u.get("translated_text") or u.get("text") or "").strip() for u in utterances
    ]
    dubbable = [
        i
        for i, u in enumerate(utterances)
        if u.get("for_dubbing", True) and texts[i]
    ]
    excluded = set(exclude_speakers or ())

    counts = Counter(utterances[i]["speaker_id"] for i in dubbable)
    minor = set()
    if minor_speaker_max_lines > 0:
        minor = {
            speaker
            for speaker, count in counts.items()
            if count <= minor_speaker_max_lines
        }
    minor |= excluded

    plan = []
    grouped = set()

    if use_gemini:
        group: list[int] = []
        group_speakers: list[str] = []

        def flush():
            if group:
                plan.append(
                    {
                        "kind": "gemini_group",
                        "indices": list(group),
                        "speakers": list(group_speakers),
                    }
                )
                grouped.update(group)
                group.clear()
                group_speakers.clear()

        for i in dubbable:
            speaker = utterances[i]["speaker_id"]
            if speaker in minor:
                continue
            if group:
                prev = utterances[group[-1]]
                gap = float(utterances[i]["start"]) - float(prev["end"])
                chars = sum(len(texts[j]) for j in group) + len(texts[i])
                span = float(utterances[i]["end"]) - float(
                    utterances[group[0]]["start"]
                )
                new_speaker = speaker not in group_speakers
                if (
                    gap > gap_seconds
                    or (new_speaker and len(group_speakers) >= 2)
                    or chars > max_chars
                    or span > max_seconds
                ):
                    flush()
            if speaker not in group_speakers:
                group_speakers.append(speaker)
            group.append(i)
        flush()

    for i, _u in enumerate(utterances):
        if i in grouped:
            continue
        if i in dubbable:
            plan.append({"kind": "line", "index": i})
        else:
            plan.append({"kind": "skip", "index": i})

    # Plan ko utterance order me rakho (gemini_group apne pehle index par).
    def sort_key(item):
        if item["kind"] == "gemini_group":
            return item["indices"][0]
        return item["index"]

    plan.sort(key=sort_key)
    return plan


def count_gemini_requests(plan) -> int:
    """Plan me kitni Gemini requests lagengi."""
    return sum(1 for item in plan if item.get("kind") == "gemini_group")


def count_dubbable_lines(plan) -> int:
    """Plan me kitni lines actually bolni hain."""
    total = 0
    for item in plan:
        if item.get("kind") == "gemini_group":
            total += len(item.get("indices") or ())
        elif item.get("kind") == "line":
            total += 1
    return total
