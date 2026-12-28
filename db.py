import sqlite3

DB_PATH = "accruals.db"


def connect():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row  # lets us read columns by name
    con.execute("PRAGMA foreign_keys = ON")  # SQLite ignores REFERENCES without this
    return con
