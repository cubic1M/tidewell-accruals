"""The web app. Run it with: uvicorn main:app --reload"""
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


class NewMessage(BaseModel):
    id: str
    vendor_id: int
    received_at: datetime
    sender: str
    body: str
    period: str
    hours_x100: Optional[int] = None
    signed_off_date: Optional[str] = None


def rows(sql):
    result = []
    for row in connect().execute(sql):
        result.append(dict(row))
    return result


@app.get("/")
def home():
    return FileResponse("index.html")


@app.get("/periods/{period}/accruals")
def get_proposals(period: str, as_of: datetime):
    try:
        return propose(connect(), period, as_of)
    except ValueError as error:
        raise HTTPException(400, str(error))


@app.post("/periods/{period}/accruals/{vendor_id}/approve")
def post_approve(period: str, vendor_id: int, as_of: datetime):
    try:
        return approve(connect(), vendor_id, period, as_of)
    except ValueError as error:
        raise HTTPException(400, str(error))
    except LookupError as error:
        raise HTTPException(404, str(error))
    except CannotApprove as error:
        raise HTTPException(409, str(error))


@app.get("/trial-balance")
def get_trial_balance(date: date):
    return trial_balance(connect(), date.isoformat())


@app.post("/messages")
def post_message(message: NewMessage):
    try:
        add_message(connect(), **message.model_dump())  # ** passes each field by name
    except (ValueError, sqlite3.IntegrityError) as error:
        raise HTTPException(400, str(error))
    return message


@app.get("/accruals")
def get_accruals():
    return rows("SELECT * FROM accruals")


@app.get("/journal")
def get_journal():
    return rows(
        "SELECT entry_date, memo, account_code, debit_cents, credit_cents"
        " FROM journal_entries JOIN journal_lines ON entry_id = journal_entries.id"
        " ORDER BY journal_lines.id"
    )
