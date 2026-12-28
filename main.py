"""The web app. For now it only shows what is in the database.

Run it with:  uvicorn main:app --reload
"""
from fastapi import FastAPI

from db import connect

app = FastAPI()


def rows(sql):
    """Run a SELECT and return the rows as a list of dictionaries."""
    con = connect()
    result = [dict(row) for row in con.execute(sql)]
    con.close()
    return result


@app.get("/accounts")
def accounts():
    return rows("SELECT * FROM accounts")


@app.get("/vendors")
def vendors():
    return rows("SELECT * FROM vendors")


@app.get("/bills")
def bills():
    return rows("SELECT * FROM bills")


@app.get("/messages")
def messages():
    return rows("SELECT * FROM messages ORDER BY received_at")


@app.get("/journal")
def journal():
    return rows("""
        SELECT e.id AS entry_id, e.entry_date, e.memo,
               l.account_code, l.debit_cents, l.credit_cents
        FROM journal_entries e
        JOIN journal_lines l ON l.entry_id = e.id
        ORDER BY e.id, l.id
    """)
