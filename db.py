import sqlite3


def connect(path="accruals.db"):
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row  # read columns by name
    con.execute("PRAGMA foreign_keys = ON")  # make REFERENCES work
    return con
