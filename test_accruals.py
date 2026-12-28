"""Run with:  pytest"""
import sqlite3
from datetime import datetime

import pytest

from accruals import CannotApprove, approve, propose
from db import connect
from ledger import post_entry
from seed import seed

OCT_7_NOON = datetime.fromisoformat("2026-10-07T12:00-04:00")
HALE = 2
COPPERLINE = 4


def fresh_db():
    """A throwaway in-memory database with the seed data. Never the real file."""
    con = connect(":memory:")
    seed(con)
    return con


def rows_at(as_of_text):
    """Propose September as of a time, keyed by vendor name."""
    rows = propose(fresh_db(), "2026-09", datetime.fromisoformat(as_of_text))
    return {row["vendor"]: row for row in rows}


def count_entries(con):
    return con.execute("SELECT COUNT(*) FROM journal_entries").fetchone()[0]


# ---- Proposing ----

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


# ---- Approving ----

def test_approving_posts_two_balanced_entries_on_the_right_dates():
    con = fresh_db()
    accrual = approve(con, HALE, "2026-09", OCT_7_NOON)
    assert accrual["amount_cents"] == 1822500

    find = "SELECT * FROM journal_entries WHERE id = ?"
    posted = con.execute(find, (accrual["accrual_entry_id"],)).fetchone()
    reversal = con.execute(find, (accrual["reversal_entry_id"],)).fetchone()
    assert posted["entry_date"] == "2026-09-30"
    assert reversal["entry_date"] == "2026-10-01"
    assert reversal["reverses_entry_id"] == posted["id"]

    totals = "SELECT SUM(debit_cents), SUM(credit_cents) FROM journal_lines WHERE entry_id = ?"
    assert tuple(con.execute(totals, (posted["id"],)).fetchone()) == (1822500, 1822500)
    assert tuple(con.execute(totals, (reversal["id"],)).fetchone()) == (1822500, 1822500)


def test_approving_twice_adds_nothing():
    con = fresh_db()
    first = approve(con, HALE, "2026-09", OCT_7_NOON)
    entries_after_first = count_entries(con)
    second = approve(con, HALE, "2026-09", OCT_7_NOON)
    assert second == first
    assert count_entries(con) == entries_after_first


def test_copperline_cannot_be_approved():
    con = fresh_db()
    with pytest.raises(CannotApprove):
        approve(con, COPPERLINE, "2026-09", OCT_7_NOON)
    assert count_entries(con) == 2  # still only the two bills


# ---- The journal ----

def test_an_unbalanced_entry_is_refused():
    con = fresh_db()
    with pytest.raises(ValueError):
        post_entry(con, "2026-09-30", "bad", [(6000, 100, 0), (2100, 0, 99)])
    assert count_entries(con) == 2


def test_a_posted_entry_cannot_be_edited_or_deleted():
    con = fresh_db()
    for sql in [
        "UPDATE journal_entries SET memo = 'changed'",
        "DELETE FROM journal_entries",
        "UPDATE journal_lines SET debit_cents = 1 WHERE debit_cents > 0",
        "DELETE FROM journal_lines",
    ]:
        with pytest.raises(sqlite3.DatabaseError):
            con.execute(sql)
