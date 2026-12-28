"""Builds a fresh accruals.db. Run it with: python seed.py"""
import os

from db import connect
from ledger import post_entry


def seed(con):
    con.executescript(open("schema.sql").read())

    con.executemany("INSERT INTO accounts VALUES (?, ?)", [
        (2000, "Accounts Payable"),
        (2100, "Accrued Expenses"),
        (6000, "Vendor Expenses"),
    ])

    # id, name, rate_type, rate_cents
    con.executemany("INSERT INTO vendors VALUES (?, ?, ?, ?)", [
        (1, "Brightline Consulting", "fixed", 3000000),
        (2, "Hale & Ostrow LLP", "hourly", 45000),
        (3, "Mira Okafor", "hourly", 9500),
        (4, "Copperline Security", "fixed", 950000),
    ])

    # id, vendor_id, period, booked_date, amount_cents
    bills = [
        ("MO-0915", 3, "2026-09", "2026-09-16", 475000),
        ("CS-4471", 4, "2026-09", "2026-09-30", 950000),
    ]
    for bill in bills:
        con.execute("INSERT INTO bills VALUES (?, ?, ?, ?, ?)", bill)
        # Book it: debit Vendor Expenses, credit Accounts Payable.
        post_entry(con, bill[3], "Bill " + bill[0], [(6000, bill[4], 0), (2000, 0, bill[4])])

    # id, vendor_id, received_at, sender, body, period, hours_x100, signed_off_date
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
    if os.path.exists("accruals.db"):
        os.remove("accruals.db")
    seed(connect())
    print("Seeded accruals.db")
