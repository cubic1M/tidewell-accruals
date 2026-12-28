"""Builds a fresh database and loads the data from the interview document.

Run it with:  python seed.py
"""
import os

from db import DB_PATH, connect


def seed(con):
    """Create the tables in an empty database and load the data."""
    con.executescript(open("schema.sql").read())

    con.executemany("INSERT INTO accounts VALUES (?, ?)", [
        (2000, "Accounts Payable"),
        (2100, "Accrued Expenses"),
        (6000, "Vendor Expenses"),
    ])

    # id, name, rate_type, rate_cents, terms
    con.executemany("INSERT INTO vendors VALUES (?, ?, ?, ?, ?)", [
        (1, "Brightline Consulting", "fixed", 3000000,
         "$30,000 for each monthly milestone, billed after Tidewell signs it off."),
        (2, "Hale & Ostrow LLP", "hourly", 45000,
         "$450 an hour. Billed around the 20th of the next month."),
        (3, "Mira Okafor", "hourly", 9500,
         "$95 an hour. Bills twice a month."),
        (4, "Copperline Security", "fixed", 950000,
         "$9,500 for a security test. Billed when it's done."),
    ])

    # id, vendor_id, covers_start, covers_end, booked_date, amount_cents
    bills = [
        ("MO-0915", 3, "2026-09-01", "2026-09-15", "2026-09-16", 475000),
        ("CS-4471", 4, "2026-09-01", "2026-09-30", "2026-09-30", 950000),
    ]

    for bill in bills:
        bill_id, booked_date, amount_cents = bill[0], bill[4], bill[5]
        con.execute("INSERT INTO bills VALUES (?, ?, ?, ?, ?, ?)", bill)

        # Book the bill: debit Vendor Expenses, credit Accounts Payable.
        entry = con.execute(
            "INSERT INTO journal_entries (entry_date, memo, bill_id) VALUES (?, ?, ?)",
            (booked_date, "Bill " + bill_id, bill_id),
        )
        con.execute(
            "INSERT INTO journal_lines (entry_id, account_code, debit_cents) VALUES (?, 6000, ?)",
            (entry.lastrowid, amount_cents),
        )
        con.execute(
            "INSERT INTO journal_lines (entry_id, account_code, credit_cents) VALUES (?, 2000, ?)",
            (entry.lastrowid, amount_cents),
        )

    # id, vendor_id, received_at, sender, body, period, hours_x100, signed_off_date
    # The hours and the sign-off date were read from each message by hand.
    con.executemany("INSERT INTO messages VALUES (?, ?, ?, ?, ?, ?, ?, ?)", [
        ("M-1", 3, "2026-10-01T17:40:00-04:00", "Mira Okafor (timesheet)",
         "September 1 to 30: 112.0 hours on the scheduling API. Approved by Dana Whitfield.",
         "2026-09", 11200, None),
        ("M-2", 1, "2026-10-03T14:20:00-04:00", "Priya Raman",
         "Hi Dana, your team signed off the September milestone on September 29. "
         "We'll invoice the $30,000 mid-October.",
         "2026-09", None, "2026-09-29"),
        ("M-3", 2, "2026-10-05T10:31:00-04:00", "Tom Hale",
         "Dana, for September we recorded 38.5 hours on the vendor contract review. "
         "Invoice goes out around the 20th as usual.",
         "2026-09", 3850, None),
        ("M-4", 2, "2026-10-07T08:50:00-04:00", "Tom Hale",
         "Correction to my note on Monday: September was 40.5 hours, not 38.5. "
         "Sorry about that.",
         "2026-09", 4050, None),
    ])

    con.commit()


if __name__ == "__main__":
    # Start clean every time, so running this twice gives the same result.
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    con = connect()
    seed(con)
    con.close()
    print("Seeded", DB_PATH)
