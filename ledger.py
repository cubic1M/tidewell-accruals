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


def trial_balance(con, on_date):
    """Every account's balance from all lines dated on or before on_date ('2026-09-30')."""
    rows = con.execute(
        """
        SELECT a.code, a.name,
               COALESCE(SUM(l.debit_cents), 0) AS debits,
               COALESCE(SUM(l.credit_cents), 0) AS credits
        FROM accounts a
        LEFT JOIN journal_lines l ON l.account_code = a.code
             AND l.entry_id IN (SELECT id FROM journal_entries WHERE entry_date <= ?)
        GROUP BY a.code
        ORDER BY a.code
        """,
        (on_date,),
    ).fetchall()

    accounts = []
    for row in rows:
        net = row["debits"] - row["credits"]  # above zero is a debit balance
        accounts.append({
            "code": row["code"],
            "name": row["name"],
            "debit_cents": max(net, 0),
            "credit_cents": max(-net, 0),
        })
    return {
        "date": on_date,
        "accounts": accounts,
        "total_debits_cents": sum(a["debit_cents"] for a in accounts),
        "total_credits_cents": sum(a["credit_cents"] for a in accounts),
    }
