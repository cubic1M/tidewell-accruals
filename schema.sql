-- Money is whole cents. Hours are stored times 100 (38.5 hours is 3850).

CREATE TABLE accounts (
    code INTEGER PRIMARY KEY,
    name TEXT NOT NULL
);

CREATE TABLE vendors (
    id         INTEGER PRIMARY KEY,
    name       TEXT NOT NULL,
    rate_type  TEXT NOT NULL CHECK (rate_type IN ('hourly', 'fixed')),
    rate_cents INTEGER NOT NULL
);

CREATE TABLE bills (
    id           TEXT PRIMARY KEY,
    vendor_id    INTEGER NOT NULL REFERENCES vendors(id),
    period       TEXT NOT NULL,
    booked_date  TEXT NOT NULL,
    amount_cents INTEGER NOT NULL
);

-- A message states hours or a sign-off date. The other one is empty.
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

CREATE TABLE journal_entries (
    id                INTEGER PRIMARY KEY,
    entry_date        TEXT NOT NULL,
    memo              TEXT NOT NULL,
    reverses_entry_id INTEGER REFERENCES journal_entries(id)
);

-- Each line is a debit or a credit, never both.
CREATE TABLE journal_lines (
    id           INTEGER PRIMARY KEY,
    entry_id     INTEGER NOT NULL REFERENCES journal_entries(id),
    account_code INTEGER NOT NULL REFERENCES accounts(code),
    debit_cents  INTEGER NOT NULL,
    credit_cents INTEGER NOT NULL,
    CHECK (debit_cents >= 0 AND credit_cents >= 0),
    CHECK ((debit_cents = 0) != (credit_cents = 0))
);

-- Posted entries never change.
CREATE TRIGGER entries_no_update BEFORE UPDATE ON journal_entries
BEGIN SELECT RAISE(ABORT, 'posted entries never change'); END;

CREATE TRIGGER entries_no_delete BEFORE DELETE ON journal_entries
BEGIN SELECT RAISE(ABORT, 'posted entries never change'); END;

CREATE TRIGGER lines_no_update BEFORE UPDATE ON journal_lines
BEGIN SELECT RAISE(ABORT, 'posted entries never change'); END;

CREATE TRIGGER lines_no_delete BEFORE DELETE ON journal_lines
BEGIN SELECT RAISE(ABORT, 'posted entries never change'); END;

-- One approved accrual. UNIQUE stops a vendor being posted twice for a period.
CREATE TABLE accruals (
    id                INTEGER PRIMARY KEY,
    vendor_id         INTEGER NOT NULL REFERENCES vendors(id),
    period            TEXT NOT NULL,
    amount_cents      INTEGER NOT NULL,
    as_of             TEXT NOT NULL,
    message_ids       TEXT NOT NULL,
    bill_ids          TEXT NOT NULL,
    accrual_entry_id  INTEGER NOT NULL REFERENCES journal_entries(id),
    reversal_entry_id INTEGER NOT NULL REFERENCES journal_entries(id),
    UNIQUE (vendor_id, period)
);
