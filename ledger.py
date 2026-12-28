def post_entry(con, entry_date, memo, lines, reverses_entry_id=None):
    """The only way into the journal. lines is a list of (account, debit, credit)."""
    debits = 0
    credits = 0
    for account, debit, credit in lines:
        debits += debit
        credits += credit
    if debits != credits or debits <= 0:
        raise ValueError("entry does not balance")

    entry_id = con.execute(
        "INSERT INTO journal_entries (entry_date, memo, reverses_entry_id) VALUES (?, ?, ?)",
        (entry_date, memo, reverses_entry_id),
    ).lastrowid
    for account, debit, credit in lines:
        con.execute(
            "INSERT INTO journal_lines (entry_id, account_code, debit_cents, credit_cents)"
            " VALUES (?, ?, ?, ?)",
            (entry_id, account, debit, credit),
        )
    return entry_id


def trial_balance(con, on_date):
    """Each account's balance from every line dated on or before on_date."""
    result = {"accounts": [], "total_debits_cents": 0, "total_credits_cents": 0}
    for account in con.execute("SELECT * FROM accounts ORDER BY code").fetchall():
        net = con.execute(
            "SELECT COALESCE(SUM(debit_cents - credit_cents), 0) FROM journal_lines"
            " JOIN journal_entries ON journal_entries.id = journal_lines.entry_id"
            " WHERE account_code = ? AND entry_date <= ?",
            (account["code"], on_date),
        ).fetchone()[0]
        debit = 0
        credit = 0
        if net > 0:
            debit = net
        else:
            credit = -net
        result["accounts"].append({"code": account["code"], "name": account["name"],
                                   "debit_cents": debit, "credit_cents": credit})
        result["total_debits_cents"] += debit
        result["total_credits_cents"] += credit
    return result
