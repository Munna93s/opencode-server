"""Hindi voice catalog.

Edge TTS ships only two Hindi voices (Madhur = male, Swara = female).  To give
every character a recognisably different voice we derive variants with pitch
shifts (ffmpeg), which is free, offline and instant.

Child voices are a pitched-up adult voice, because there is no free Hindi
children's TTS.  If a real child model is added later (Voicebox / OmniVoice),
only this file has to change.
"""

from dataclasses import dataclass
from typing import Dict, List


@dataclass(frozen=True)
class VoiceVariant:
    id: str
    label: str
    gender: str  # Male | Female
    kind: str  # adult_male | adult_female | child
    base: str  # Edge TTS short name
    semitones: float = 0.0
    tempo: float = 1.0

    @property
    def is_shifted(self) -> bool:
        return self.semitones != 0.0 or self.tempo != 1.0


MALE = "hi-IN-MadhurNeural"
FEMALE = "hi-IN-SwaraNeural"

VOICE_VARIANTS: List[VoiceVariant] = [
    # --- adult male
    VoiceVariant("male_1", "Male - normal", "Male", "adult_male", MALE),
    VoiceVariant("male_2", "Male - deep / bhaari", "Male", "adult_male", MALE, -3.5),
    VoiceVariant("male_3", "Male - young / halka", "Male", "adult_male", MALE, 2.5, 1.02),
    VoiceVariant("male_4", "Male - very deep", "Male", "adult_male", MALE, -6.0),
    VoiceVariant("male_5", "Male - sharp", "Male", "adult_male", MALE, 4.5),
    VoiceVariant("male_6", "Male - slow / shaant", "Male", "adult_male", MALE, 1.0, 0.94),
    VoiceVariant("male_7", "Male - fast / tez", "Male", "adult_male", MALE, -1.8, 1.06),
    # --- adult female
    VoiceVariant("female_1", "Female - normal", "Female", "adult_female", FEMALE),
    VoiceVariant("female_2", "Female - soft", "Female", "adult_female", FEMALE, 2.0),
    VoiceVariant("female_3", "Female - mature", "Female", "adult_female", FEMALE, -3.0),
    VoiceVariant("female_4", "Female - bright", "Female", "adult_female", FEMALE, 4.0),
    VoiceVariant("female_5", "Female - low", "Female", "adult_female", FEMALE, -5.0, 0.98),
    VoiceVariant("female_6", "Female - slow / shaant", "Female", "adult_female", FEMALE, 1.2, 0.94),
    VoiceVariant("female_7", "Female - fast / tez", "Female", "adult_female", FEMALE, -1.5, 1.06),
    # --- children (pitched up; fastest free approximation)
    VoiceVariant("child_1", "Bachcha - ladki", "Female", "child", FEMALE, 6.0, 1.05),
    VoiceVariant("child_2", "Bachcha - ladka", "Male", "child", MALE, 7.0, 1.06),
]

BY_ID: Dict[str, VoiceVariant] = {v.id: v for v in VOICE_VARIANTS}


def catalog() -> List[dict]:
    return [
        {
            "id": v.id,
            "label": v.label,
            "gender": v.gender,
            "kind": v.kind,
        }
        for v in VOICE_VARIANTS
    ]


ADULT_POOLS = {
    "Male": ["male_1", "male_2", "male_3", "male_4", "male_5", "male_6", "male_7"],
    "Female": [
        "female_1", "female_2", "female_3", "female_4", "female_5", "female_6", "female_7"
    ],
}
CHILD_VOICE = {"Male": "child_2", "Female": "child_1"}
CHILD_MAX_AGE = 16.0


def default_assignment(speakers: List[dict]) -> Dict[str, str]:
    """Different voice per speaker, matching gender and (roughly) age."""
    used: Dict[str, int] = {"Male": 0, "Female": 0}
    result: Dict[str, str] = {}

    for speaker in speakers:
        gender = (
            "Male"
            if str(speaker.get("gender", "")).lower().startswith("m")
            else "Female"
        )

        age = speaker.get("age")
        try:
            age_value = float(age) if age is not None else 30.0
        except (TypeError, ValueError):
            age_value = 30.0

        if age_value < CHILD_MAX_AGE:
            result[speaker["speaker_id"]] = CHILD_VOICE[gender]
            continue

        pool = ADULT_POOLS[gender]
        result[speaker["speaker_id"]] = pool[used[gender] % len(pool)]
        used[gender] += 1

    return result
