# Tidewell accruals

Proposes September's accruals, posts them when a person approves, and
reverses them on October 1. Python, FastAPI and SQLite.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python seed.py                # build a fresh accruals.db
.venv/bin/uvicorn main:app --reload     # then open http://127.0.0.1:8000
.venv/bin/pytest                        # run the tests
```
