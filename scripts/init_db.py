import json
import pathlib
import sqlite3

BASE = pathlib.Path(__file__).resolve().parent.parent


def init_db(db_path=None):
    db_path = pathlib.Path(db_path) if db_path else BASE / "data" / "app.db"
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()

    schema = (BASE / "app" / "db" / "schema.sql").read_text(encoding="utf-8")
    seed = json.loads((BASE / "data" / "seed.json").read_text(encoding="utf-8"))

    con = sqlite3.connect(db_path)
    con.executescript(schema)
    con.executemany(
        "INSERT INTO orders(id,user_id,amount,status,created_at,opened) VALUES(?,?,?,?,?,?)",
        [(o["id"], o["user_id"], o["amount"], o["status"], o["created_at"], o["opened"])
         for o in seed["orders"]],
    )
    con.executemany(
        "INSERT INTO logistics(order_id,node,happened_at,description) VALUES(?,?,?,?)",
        [(l["order_id"], l["node"], l["happened_at"], l["description"])
         for l in seed["logistics"]],
    )
    con.commit()
    return con


if __name__ == "__main__":
    con = init_db()
    print("orders:", con.execute("select count(*) from orders").fetchone()[0])