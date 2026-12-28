"""The only place that writes to the journal."""


def post_entry(con, entry_date, memo, lines, bill_id=None, reverses_entry_id=None):
    """Post one journal entry and return its id.

    lines is a list of (account_code, debit_cents, credit_cents).
    It does not commit. The caller decides when to save.
    """
    debits = sum(line[1] for line in lines)
    credits = sum(line[2] for line in lines)
    if debits != credits or debits <= 0:
        raise ValueError(f"entry does not balance: debits {debits}, credits {credits}")

    entry = con.execute(
        "INSERT INTO journal_entries (entry_date, memo, bill_id, reverses_entry_id) VALUES (?, ?, ?, ?)",
        (entry_date, memo, bill_id, reverses_entry_id),
    )
    for account_code, debit_cents, credit_cents in lines:
        con.execute(
            "INSERT INTO journal_lines (entry_id, account_code, debit_cents, credit_cents) VALUES (?, ?, ?, ?)",
            (entry.lastrowid, account_code, debit_cents, credit_cents),
        )
    return entry.lastrowid
