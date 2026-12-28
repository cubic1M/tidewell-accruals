import calendar
from datetime import date, datetime, timedelta

from ledger import post_entry


class CannotApprove(Exception):
    pass


def propose(con, period, as_of):
    """One proposal row per vendor. Posts nothing."""
    rows = []
    for vendor in con.execute("SELECT * FROM vendors ORDER BY id").fetchall():
        rows.append(propose_vendor(con, vendor, period, as_of))
    return rows


def propose_vendor(con, vendor, period, as_of):
    if as_of.tzinfo is None:
        raise ValueError("as_of must include a timezone, like 2026-10-07T12:00-04:00")
    row = {"vendor_id": vendor["id"], "vendor": vendor["name"], "status": "review",
           "amount_cents": None, "detail": "", "message_ids": [], "bill_ids": []}
    key = (vendor["id"], period)

    billed = 0
    for bill in con.execute("SELECT * FROM bills WHERE vendor_id = ? AND period = ?", key):
        billed += bill["amount_cents"]
        row["bill_ids"].append(bill["id"])

    cost = None
    newest = None
    if vendor["rate_type"] == "fixed" and row["bill_ids"]:
        cost = vendor["rate_cents"]  # a bill proves the work was done
    for message in con.execute("SELECT * FROM messages WHERE vendor_id = ? AND period = ?", key):
        received = datetime.fromisoformat(message["received_at"])
        if received > as_of:
            continue  # had not arrived yet
        if vendor["rate_type"] == "fixed" and message["signed_off_date"]:
            cost = vendor["rate_cents"]
            row["message_ids"].append(message["id"])
        if vendor["rate_type"] == "hourly" and message["hours_x100"] is not None:
            if newest is None or received > newest:  # the latest hours win
                newest = received
                cost = message["hours_x100"] * vendor["rate_cents"] // 100
                row["message_ids"] = [message["id"]]

    if cost is None:
        row["detail"] = "missing: no hours, sign-off or bill had arrived"
    elif cost > billed:
        row["status"] = "accrue"
        row["amount_cents"] = cost - billed
    elif cost == billed:
        row["status"] = "no accrual"
        row["detail"] = "bills already cover the full cost"
    else:
        row["detail"] = "bills are more than the cost"
    return row


def approve(con, vendor_id, period, as_of):
    """Post the accrual and its reversal. The amount is worked out here, never sent in."""
    vendor = con.execute("SELECT * FROM vendors WHERE id = ?", (vendor_id,)).fetchone()
    if vendor is None:
        raise LookupError("vendor not found")
    find = "SELECT * FROM accruals WHERE vendor_id = ? AND period = ?"
    existing = con.execute(find, (vendor_id, period)).fetchone()
    if existing:
        return dict(existing)  # already approved: post nothing new
    row = propose_vendor(con, vendor, period, as_of)
    if row["status"] != "accrue":
        raise CannotApprove(row["status"] + ": " + row["detail"])

    year = int(period[:4])
    month = int(period[5:])
    last_day = date(year, month, calendar.monthrange(year, month)[1])
    next_day = last_day + timedelta(days=1)
    amount = row["amount_cents"]
    memo = period + " " + vendor["name"]

    with con:  # one transaction: all three are saved, or none
        accrual_id = post_entry(con, last_day.isoformat(), "Accrual " + memo,
                                [(6000, amount, 0), (2100, 0, amount)])
        reversal_id = post_entry(con, next_day.isoformat(), "Reversal " + memo,
                                 [(2100, amount, 0), (6000, 0, amount)], accrual_id)
        con.execute(
            "INSERT INTO accruals (vendor_id, period, amount_cents, as_of, message_ids,"
            " bill_ids, accrual_entry_id, reversal_entry_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (vendor_id, period, amount, as_of.isoformat(), ",".join(row["message_ids"]),
             ",".join(row["bill_ids"]), accrual_id, reversal_id),
        )
    return dict(con.execute(find, (vendor_id, period)).fetchone())


def add_message(con, id, vendor_id, received_at, sender, body, period,
                hours_x100=None, signed_off_date=None):
    """A new message must be later than every saved one, so old as_of answers never change."""
    if received_at.tzinfo is None:
        raise ValueError("received_at must include a timezone")
    for saved in con.execute("SELECT received_at FROM messages").fetchall():
        if received_at <= datetime.fromisoformat(saved["received_at"]):
            raise ValueError("received_at must be later than the newest saved message")
    with con:
        con.execute("INSERT INTO messages VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (id, vendor_id, received_at.isoformat(), sender, body, period,
                     hours_x100, signed_off_date))
