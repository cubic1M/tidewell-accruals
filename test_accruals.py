"""Run with:  pytest"""
import sqlite3
from datetime import datetime

import pytest

from accruals import CannotApprove, add_message, approve, propose
from db import connect
from ledger import post_entry, trial_balance
from seed import seed

OCT_7_NOON = datetime.fromisoformat("2026-10-07T12:00-04:00")
BRIGHTLINE = 1
HALE = 2
MIRA = 3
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


# ---- Trial balance ----

def test_trial_balance_after_approving_all_three():
    con = fresh_db()
    for vendor_id in [BRIGHTLINE, HALE, MIRA]:
        approve(con, vendor_id, "2026-09", OCT_7_NOON)

    def balances(on_date):
        result = trial_balance(con, on_date)
        assert result["total_debits_cents"] == result["total_credits_cents"]
        return {a["code"]: (a["debit_cents"], a["credit_cents"]) for a in result["accounts"]}

    sep_30 = balances("2026-09-30")
    assert sep_30[6000] == (6836500, 0)
    assert sep_30[2000] == (0, 1425000)
    assert sep_30[2100] == (0, 5411500)

    oct_1 = balances("2026-10-01")
    assert oct_1[6000] == (1425000, 0)
    assert oct_1[2000] == (0, 1425000)
    assert oct_1[2100] == (0, 0)


# ---- New messages ----

def hale_at(con, as_of_text):
    rows = propose(con, "2026-09", datetime.fromisoformat(as_of_text))
    return rows[HALE - 1]


def test_a_new_message_does_not_change_an_old_as_of():
    con = fresh_db()
    oct_8_9am = datetime.fromisoformat("2026-10-08T09:00-04:00")
    add_message(con, "M-5", HALE, oct_8_9am, "Tom Hale", "September was 50.0 hours.", "2026-09", 5000)

    assert hale_at(con, "2026-10-07T12:00-04:00")["amount_cents"] == 1822500
    assert hale_at(con, "2026-10-08T12:00-04:00")["amount_cents"] == 2250000
    assert hale_at(con, "2026-10-08T12:00-04:00")["message_ids"] == ["M-5"]


def test_a_message_with_no_timezone_or_an_old_time_is_rejected():
    con = fresh_db()
    for bad_time in ["2026-10-08T09:00", "2026-10-06T09:00-04:00"]:
        with pytest.raises(ValueError):
            add_message(con, "M-5", HALE, datetime.fromisoformat(bad_time), "Tom Hale", "x", "2026-09", 5000)
