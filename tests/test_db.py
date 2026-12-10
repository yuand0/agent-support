import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts.init_db import init_db  # noqa: E402


def test_seed_count(tmp_path):
    con = init_db(tmp_path / "test.db")
    assert con.execute("select count(*) from orders").fetchone()[0] == 50
    assert con.execute("select count(*) from orders where amount > 500").fetchone()[0] == 2
    assert con.execute("select count(*) from orders where user_id='user_2'").fetchone()[0] == 1
    assert con.execute("select count(*) from orders where status='delivered'").fetchone()[0] >= 2