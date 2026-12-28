-- All money is stored as whole cents (INTEGER). $4,750.00 is 475000.

CREATE TABLE accounts (
    code INTEGER PRIMARY KEY,
    name TEXT NOT NULL
);

-- rate_type says how the vendor charges: per hour, or one fixed fee.
-- rate_cents is the hourly rate or the fixed fee, in cents.
CREATE TABLE vendors (
    id         INTEGER PRIMARY KEY,
    name       TEXT NOT NULL,
    rate_type  TEXT NOT NULL CHECK (rate_type IN ('hourly', 'fixed')),
    rate_cents INTEGER NOT NULL,
    terms      TEXT NOT NULL
);

CREATE TABLE bills (
    id           TEXT PRIMARY KEY,
    vendor_id    INTEGER NOT NULL REFERENCES vendors(id),
    covers_start TEXT NOT NULL,
    covers_end   TEXT NOT NULL,
    booked_date  TEXT NOT NULL,
    amount_cents INTEGER NOT NULL
);

-- received_at keeps the timezone, like 2026-10-01T17:40:00-04:00.
-- period is the month the message talks about, like 2026-09.
-- A message states hours OR a sign-off date. The other one stays empty.
-- hours_x100 is hours times 100, so 38.5 hours is 3850 (no decimals).
CREATE TABLE messages (
    id              TEXT PRIMARY KEY,
    vendor_id       INTEGER NOT NULL REFERENCES vendors(id),
    received_at     TEXT NOT NULL,
    sender          TEXT NOT NULL,
    body            TEXT NOT NULL,
    period          TEXT NOT NULL,
    hours_x100      INTEGER,
    signed_off_date TEXT
);

-- One journal entry has two or more lines.
CREATE TABLE journal_entries (
    id         INTEGER PRIMARY KEY,
    entry_date TEXT NOT NULL,
    memo       TEXT NOT NULL,
    bill_id    TEXT REFERENCES bills(id)
);

-- Each line is a debit or a credit, never both.
CREATE TABLE journal_lines (
    id           INTEGER PRIMARY KEY,
    entry_id     INTEGER NOT NULL REFERENCES journal_entries(id),
    account_code INTEGER NOT NULL REFERENCES accounts(code),
    debit_cents  INTEGER NOT NULL DEFAULT 0,
    credit_cents INTEGER NOT NULL DEFAULT 0,
    CHECK (debit_cents >= 0 AND credit_cents >= 0),
    CHECK ((debit_cents = 0) != (credit_cents = 0))
);
