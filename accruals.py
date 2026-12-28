"""Works out what to accrue for each vendor, and posts it when a person approves."""
import calendar
from datetime import date, datetime, timedelta

from ledger import post_entry


class CannotApprove(Exception):
    """The proposal is not an "accrue", so there is nothing to post."""


def money(cents):
    """Show whole cents as dollars, like 1822500 -> 18,225.00."""
    return f"{cents // 100:,}.{cents % 100:02d}"


def propose(con, period, as_of):
    """Return one row per vendor for a period like '2026-09'."""
    if as_of.tzinfo is None:
        raise ValueError("as_of must include a timezone, like 2026-10-07T12:00-04:00")
    vendors = con.execute("SELECT * FROM vendors ORDER BY id").fetchall()
    return [propose_vendor(con, vendor, period, as_of) for vendor in vendors]


def propose_vendor(con, vendor, period, as_of):
    row = {
        "vendor_id": vendor["id"],
        "vendor": vendor["name"],
        "status": "review",
        "amount_cents": None,
        "detail": "",
        "message_ids": [],
        "bill_ids": [],
        "math": "",
    }

    # Messages about this period that had arrived by as_of, oldest first.
    messages = con.execute(
        "SELECT * FROM messages WHERE vendor_id = ? AND period = ?",
        (vendor["id"], period),
    ).fetchall()
    messages = [m for m in messages if datetime.fromisoformat(m["received_at"]) <= as_of]
    messages.sort(key=lambda m: datetime.fromisoformat(m["received_at"]))

    # Bills for this period that are already in the books.
    bills = con.execute(
        "SELECT * FROM bills WHERE vendor_id = ? AND covers_start LIKE ?",
        (vendor["id"], period + "%"),
    ).fetchall()
    billed = sum(bill["amount_cents"] for bill in bills)
    row["bill_ids"] = [bill["id"] for bill in bills]

    # Step 1: work out the cost of the work done.
    if vendor["rate_type"] == "hourly":
        hours_messages = [m for m in messages if m["hours_x100"] is not None]
        if not hours_messages:
            row["detail"] = "missing: a message stating the hours"
            return row
        latest = hours_messages[-1]  # the newest one wins, so a correction replaces the old note
        cost = latest["hours_x100"] * vendor["rate_cents"] // 100
        row["message_ids"] = [latest["id"]]
        row["math"] = f"{latest['hours_x100'] / 100} hours x {money(vendor['rate_cents'])} = {money(cost)}"
    else:
        sign_offs = [m for m in messages if m["signed_off_date"] is not None]
        if not sign_offs and not bills:
            row["detail"] = "missing: a sign-off message or a bill proving the work was done"
            return row
        cost = vendor["rate_cents"]
        row["message_ids"] = [m["id"] for m in sign_offs]
        row["math"] = f"fixed fee {money(cost)}"

    # Step 2: take away what is already billed.
    accrual = cost - billed
    row["math"] += f"; minus bills {money(billed)}"

    if accrual > 0:
        row["status"] = "accrue"
        row["amount_cents"] = accrual
        row["math"] += f" = {money(accrual)}"
    elif accrual == 0:
        row["status"] = "no accrual"
        row["detail"] = "bills already in the books cover the full cost"
    else:
        row["detail"] = "bills are more than the cost"
    return row


def approve(con, vendor_id, period, as_of):
    """Post the accrual and its reversal for one vendor. Return the accruals row."""
    # Work out the amount again here. The caller never sends an amount.
    rows = [row for row in propose(con, period, as_of) if row["vendor_id"] == vendor_id]
    if not rows:
        raise LookupError("vendor not found")
    row = rows[0]

    # Already approved? Post nothing new and return what is there.
    find = "SELECT * FROM accruals WHERE vendor_id = ? AND period = ?"
    existing = con.execute(find, (vendor_id, period)).fetchone()
    if existing:
        return dict(existing)

    if row["status"] != "accrue":
        raise CannotApprove(row["status"] + ": " + row["detail"])

    # The last day of the period, and the day after it.
    year, month = int(period[:4]), int(period[5:])
    last_day = date(year, month, calendar.monthrange(year, month)[1])
    next_day = last_day + timedelta(days=1)
    amount = row["amount_cents"]

    with con:  # one transaction: everything is saved, or nothing is
        accrual_id = post_entry(
            con, last_day.isoformat(), f"Accrual {period} {row['vendor']}",
            [(6000, amount, 0), (2100, 0, amount)],
        )
        reversal_id = post_entry(
            con, next_day.isoformat(), f"Reversal of accrual {period} {row['vendor']}",
            [(2100, amount, 0), (6000, 0, amount)],
            reverses_entry_id=accrual_id,
        )
        con.execute(
            "INSERT INTO accruals (vendor_id, period, amount_cents, as_of, message_ids,"
            " bill_ids, accrual_entry_id, reversal_entry_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (vendor_id, period, amount, as_of.isoformat(), ",".join(row["message_ids"]),
             ",".join(row["bill_ids"]), accrual_id, reversal_id),
        )
    return dict(con.execute(find, (vendor_id, period)).fetchone())


def add_message(con, id, vendor_id, received_at, sender, body, period,
                hours_x100=None, signed_off_date=None):
    """Save a new message. It must be newer than every message already saved,
    so an old as_of can never start seeing something new."""
    if received_at.tzinfo is None:
        raise ValueError("received_at must include a timezone")
    saved = con.execute("SELECT received_at FROM messages").fetchall()
    newest = max(datetime.fromisoformat(row["received_at"]) for row in saved)
    if received_at <= newest:
        raise ValueError("received_at must be later than the newest saved message")
    with con:
        con.execute(
            "INSERT INTO messages VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (id, vendor_id, received_at.isoformat(), sender, body, period,
             hours_x100, signed_off_date),
        )
