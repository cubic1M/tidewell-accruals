"""Works out what to accrue for each vendor. It only proposes. It posts nothing."""
from datetime import datetime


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
