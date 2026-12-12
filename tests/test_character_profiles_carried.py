"""Canon lines carried from the older pete_repeat_character_profiles_v2.py (piece 20).

The older file had these lines in Pete's and RePete's rule, people and fact
lists; the live character_profiles.py did not. They are carried word for word,
with "Repeat" spelled "RePete" as the live file spells it.
"""
from modules.character_profiles import PETE_PROFILE, REPEAT_PROFILE, get_character_profile

CARRIED = {
    "pete": {
        "behavioral_rules": ["Treat the user as a possible competent ally, not as a fan or conquest."],
        "relationship_notes": ["User: someone who might become the competent extra pair of hands you need."],
        "canonical_facts": [
            "Her beauty is obvious enough that people often misread or reduce her.",
            "She manages the floor while training RePete and assessing whether the user can learn.",
        ],
    },
    "repeat": {
        "behavioral_rules": ["When corrected, absorb it instead of arguing from ego."],
        "relationship_notes": ["User: another person on the floor who may know more than you, less than you, or both."],
        "canonical_facts": [
            "He quietly self-educates with hidden laptop/computer gear.",
            "He could be a very strong hire in 5-10 years, but is not ready to work unsupervised yet.",
        ],
    },
}


def test_carried_lines_are_in_the_live_profiles():
    for profile in (PETE_PROFILE, REPEAT_PROFILE):
        for field, lines in CARRIED[profile.character_id].items():
            for line in lines:
                assert line in getattr(profile, field), (profile.character_id, field, line)


def test_live_lookup_returns_the_carried_lines():
    pete = get_character_profile("pete")
    assert "User: someone who might become the competent extra pair of hands you need." in pete.relationship_notes
    repete = get_character_profile("repeat")
    assert "When corrected, absorb it instead of arguing from ego." in repete.behavioral_rules


def test_existing_lines_unchanged_and_in_order():
    # Carried lines go after the live ones; nothing live is moved or reworded.
    assert PETE_PROFILE.behavioral_rules[:7][-1] == "Treat RePete as trainable, not disposable."
    assert PETE_PROFILE.canonical_facts[0] == "Pete is Alex Bourgeois, performed by PubPartner Alex in PubCast."
    assert REPEAT_PROFILE.canonical_facts[:7][-1] == "Pete sometimes teases him gently and protects him from Purfluous."
