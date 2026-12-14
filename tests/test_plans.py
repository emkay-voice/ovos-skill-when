"""The plans: next runs, skipping, moving just one run, catching up."""
from datetime import datetime

from conftest import NOW
from ovos_skill_when.plans import Plans, due_since, next_run

WEEKDAYS_7 = "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR;BYHOUR=7"


def store(tmp_path):
    return Plans(tmp_path, clock=lambda: NOW)


def test_once(tmp_path):
    p = store(tmp_path).add({"kind": "once", "at": "2026-12-14T20:40", "command": "x"})
    assert next_run(p, NOW) == datetime(2026, 12, 14, 20, 40)
    assert next_run(p, datetime(2026, 12, 14, 21, 0)) is None


def test_every_weekday(tmp_path):
    p = store(tmp_path).add({"kind": "repeat", "rrule": WEEKDAYS_7, "command": "x"})
    assert next_run(p, NOW) == datetime(2026, 12, 15, 7, 0)                 # Tuesday
    assert next_run(p, datetime(2026, 12, 18, 8, 0)) == datetime(2026, 12, 21, 7, 0)  # Fri -> Mon


def test_skip_next(tmp_path):
    plans = store(tmp_path)
    p = plans.add({"kind": "repeat", "rrule": WEEKDAYS_7, "command": "x"})
    plans.skip_next(p["id"], NOW)
    assert next_run(plans.get(p["id"]), NOW) == datetime(2026, 12, 16, 7, 0)


def test_skipping_a_one_off_removes_it(tmp_path):
    plans = store(tmp_path)
    p = plans.add({"kind": "once", "at": "2026-12-14T20:40", "command": "x"})
    plans.skip_next(p["id"], NOW)
    assert plans.get(p["id"]) is None


def test_just_today(tmp_path):
    """'I'm leaving earlier today': only the next run moves."""
    plans = store(tmp_path)
    p = plans.add({"kind": "repeat", "rrule": WEEKDAYS_7, "command": "x"})
    plans.move_next(p["id"], datetime(2026, 12, 15, 6, 30), NOW)
    p = plans.get(p["id"])
    assert next_run(p, NOW) == datetime(2026, 12, 15, 6, 30)
    assert next_run(p, datetime(2026, 12, 15, 6, 30)) == datetime(2026, 12, 16, 7, 0)


def test_kept_on_disk(tmp_path):
    store(tmp_path).add({"kind": "once", "at": "2026-12-14T20:40", "command": "x"})
    assert len(store(tmp_path).items) == 1


def test_due_since(tmp_path):
    p = store(tmp_path).add({"kind": "repeat", "rrule": WEEKDAYS_7, "command": "x"})
    # off from Monday evening to Wednesday 7:05: Wednesday's run is the newest missed one
    assert due_since(p, NOW, datetime(2026, 12, 16, 7, 5)) == datetime(2026, 12, 16, 7, 0)
    assert due_since(p, NOW, datetime(2026, 12, 14, 23, 0)) is None
