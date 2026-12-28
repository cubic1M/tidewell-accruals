"""Run with:  pytest"""
from datetime import datetime

import pytest

from accruals import propose
from db import connect
from seed import seed


def rows_at(as_of_text):
    """Seed a throwaway in-memory database and propose September as of a time."""
    con = connect(":memory:")
    seed(con)
    rows = propose(con, "2026-09", datetime.fromisoformat(as_of_text))
    return {row["vendor"]: row for row in rows}


def test_oct_7_noon():
    rows = rows_at("2026-10-07T12:00-04:00")
    assert rows["Brightline Consulting"]["amount_cents"] == 3000000
    assert rows["Hale & Ostrow LLP"]["amount_cents"] == 1822500
    assert rows["Mira Okafor"]["amount_cents"] == 589000
    assert rows["Copperline Security"]["status"] == "no accrual"


def test_oct_5_noon_uses_the_uncorrected_hours():
    rows = rows_at("2026-10-05T12:00-04:00")
    assert rows["Hale & Ostrow LLP"]["amount_cents"] == 1732500
    assert rows["Hale & Ostrow LLP"]["message_ids"] == ["M-3"]


def test_oct_3_noon_messages_have_not_arrived():
    rows = rows_at("2026-10-03T12:00-04:00")
    assert rows["Hale & Ostrow LLP"]["status"] == "review"
    assert rows["Brightline Consulting"]["status"] == "review"


def test_same_moment_in_another_timezone_gives_the_same_answer():
    # 16:00 UTC is the same moment as 12:00 at -04:00.
    assert rows_at("2026-10-07T16:00+00:00") == rows_at("2026-10-07T12:00-04:00")


def test_as_of_without_a_timezone_is_rejected():
    with pytest.raises(ValueError):
        rows_at("2026-10-07T12:00")
