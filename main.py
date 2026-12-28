"""The web app: the demo page and the endpoints behind it.

Run it with:  uvicorn main:app --reload
"""
import sqlite3
from datetime import date, datetime
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from accruals import CannotApprove, add_message, approve, propose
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


class NewMessage(BaseModel):
    id: str
    vendor_id: int
    received_at: datetime
    sender: str
    body: str
    period: str
    hours_x100: Optional[int] = None
    signed_off_date: Optional[str] = None


@app.post("/messages")
def post_message(message: NewMessage):
    con = connect()
    try:
        add_message(con, **message.model_dump())
        return message
    except (ValueError, sqlite3.IntegrityError) as error:  # bad time, duplicate id, unknown vendor
        raise HTTPException(status_code=400, detail=str(error))
    finally:
        con.close()


@app.get("/")
def home():
    return FileResponse("index.html")


@app.get("/accruals")
def approved_accruals():
    return rows("SELECT * FROM accruals")
