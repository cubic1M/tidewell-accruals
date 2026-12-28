# Tidewell accruals

A small tool that proposes September's accruals, posts them when a person
approves, and reverses them on October 1. Python, FastAPI and SQLite.

## Install

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

## Seed

Builds a fresh `accruals.db` with the accounts, vendors, bills and messages.

```bash
.venv/bin/python seed.py
```

## Run

```bash
.venv/bin/uvicorn main:app --reload
```

Then open http://127.0.0.1:8000

## Test

```bash
.venv/bin/pytest
```

## Files

- `schema.sql`: the tables, and the triggers that stop posted entries changing.
- `db.py`: opens the database.
- `seed.py`: loads the starting data.
- `ledger.py`: `post_entry`, the only way into the journal, and the trial balance.
- `accruals.py`: propose, approve, and add a message.
- `main.py`: the web endpoints.
- `index.html`: the demo page.
- `test_accruals.py`: the tests.
