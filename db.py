import sqlite3

DB_PATH = "accruals.db"


def connect(path=DB_PATH):
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row  # lets us read columns by name
    con.execute("PRAGMA foreign_keys = ON")  # SQLite ignores REFERENCES without this
    return con
