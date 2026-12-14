import os
import pathlib
import sqlite3

BASE = pathlib.Path(__file__).resolve().parents[2]


def get_conn():
    path = os.environ.get("AGENT_DB") or str(BASE / "data" / "app.db")
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    return con