"""The web app. For now it only shows what is in the database.

Run it with:  uvicorn main:app --reload
"""
from datetime import date, datetime

from fastapi import FastAPI, HTTPException

from accruals import CannotApprove, approve, propose
from db import connect
from ledger import trial_balance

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


@app.get("/periods/{period}/accruals")
def accruals(period: str, as_of: datetime):
    con = connect()
    try:
        return propose(con, period, as_of)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
    finally:
        con.close()


@app.post("/periods/{period}/accruals/{vendor_id}/approve")
def approve_accrual(period: str, vendor_id: int, as_of: datetime):
    con = connect()
    try:
        return approve(con, vendor_id, period, as_of)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error))
    except CannotApprove as error:
        raise HTTPException(status_code=409, detail=str(error))
    finally:
        con.close()


@app.get("/trial-balance")
def get_trial_balance(date: date):
    con = connect()
    result = trial_balance(con, date.isoformat())
    con.close()
    return result
