"""What and when: read by chronologia and ovos-date-parser, not by the skill."""
from datetime import datetime

import pytest

from conftest import NOW
from ovos_skill_when.understand import clean_command, understand


@pytest.mark.parametrize("lang, said, at, command", [
    ("da-DK", "tænd for varmen i bilen om en time", datetime(2026, 12, 14, 20, 40), "tænd for varmen i bilen"),
    ("da-DK", "sæt stuen til 21 grader klokken 8", datetime(2026, 12, 14, 20, 0), "sæt stuen til 21 grader"),
    ("da-DK", "klokken 7 i morgen fortæl mig vejret", datetime(2026, 12, 15, 7, 0), "fortæl mig vejret"),
    ("da-DK", "tænd lyset i køkkenet kl. 6.30", datetime(2026, 12, 15, 6, 30), "tænd lyset i køkkenet"),
    ("da-DK", "sluk lyset halv ni", datetime(2026, 12, 14, 20, 30), "sluk lyset"),
    ("en-US", "turn on the heat in the car in an hour", datetime(2026, 12, 14, 20, 40), "turn on the heat in the car"),
    ("en-US", "tell me the weather at 7 tomorrow", datetime(2026, 12, 15, 7, 0), "tell me the weather"),
])
def test_once(lang, said, at, command):
    found = understand(said, lang, NOW)
    assert found == {"kind": "once", "at": at, "command": command}


@pytest.mark.parametrize("lang, said, rule, command", [
    ("da-DK", "fortæl mig vejret hver hverdag kl 7", "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR;BYHOUR=7", "fortæl mig vejret"),
    ("da-DK", "hver mandag og torsdag kl 17 mind mig om skraldespanden", "FREQ=WEEKLY;BYDAY=MO,TH;BYHOUR=17",
     "mind mig om skraldespanden"),
    ("da-DK", "hver dag kl 8 tænd lyset", "FREQ=DAILY;BYHOUR=8", "tænd lyset"),
    ("en-US", "tell me the weather every weekday at 7", "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR;BYHOUR=7",
     "tell me the weather"),
])
def test_repeat(lang, said, rule, command):
    if "hverdag" in said:
        pytest.importorskip("chronologia")
        from chronologia import extract_recurrence
        if not extract_recurrence(said, "da", NOW):
            pytest.skip("chronologia without Danish weekday words yet (andlo/chronologia PR)")
    assert understand(said, lang, NOW) == {"kind": "repeat", "rrule": rule, "command": command}


def test_no_time_at_all():
    assert understand("tænd lyset i køkkenet", "da-DK", NOW) is None
    assert understand("fortæl om dinosaurer", "da-DK", NOW) is None


def test_a_day_without_a_clock_asks_for_one():
    found = understand("tænd lyset i morgen", "da-DK", NOW)
    assert found["kind"] == "no_time" and found["command"] == "tænd lyset"


def test_leftovers_are_taken_off():
    assert clean_command("tænd lyset i køkkenet kl", "da-DK") == "tænd lyset i køkkenet"
    assert clean_command("at turn on the light", "en-US") == "turn on the light"
