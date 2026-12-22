import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pytest  # noqa: E402

from app import tools  # noqa: E402
from scripts.init_db import init_db  # noqa: E402
from datetime import datetime, timezone

@pytest.fixture
def db(tmp_path, monkeypatch):
    path = tmp_path / "test.db"
    init_db(path)
    monkeypatch.setenv("AGENT_DB", str(path))
    return path


def test_get_order_ok(db):
    r = tools.get_order("O1001", "user_1")
    assert r["code"] == "OK"
    assert r["data"]["amount"] == 199.0


def test_get_order_not_found(db):
    r = tools.get_order("O9999", "user_1")
    assert r["code"] == "ORDER_NOT_FOUND"


def test_get_order_not_owned(db):
    r = tools.get_order("O1044", "user_1")
    assert r["code"] == "ORDER_NOT_OWNED"


def test_get_logistics_sorted(db):
    r = tools.get_logistics("O1002", "user_1")
    assert r["code"] == "OK"
    times = [n["happened_at"] for n in r["data"]["nodes"]]
    assert times == sorted(times) and times


def test_refund_policy_boundaries(db):
    opened = tools.check_refund_eligibility("O1004", "user_1")
    assert opened["code"] == "OK"
    assert opened["data"]["eligible"] is False
    assert opened["data"]["reason_code"] == "POLICY_NO_RETURN_OPENED"

    big = tools.check_refund_eligibility("O1003", "user_1")
    assert big["code"] == "OK"
    assert big["data"]["eligible"] is False
    assert big["data"]["needs_human"] is True
    assert big["data"]["reason_code"] == "AMOUNT_EXCEEDS_LIMIT"

def test_create_refund_pending(db):
    r = tools.create_refund("O1006", 200, "不想要了", "user_1","s1")
    assert r["code"] == "PENDING_CONFIRM"
    assert r["data"]["confirm_token"]
    con = tools.get_conn()
    assert con.execute("select count(*) from pending_confirm").fetchone()[0] == 1


def test_create_refund_amount_limit(db):
    r = tools.create_refund("O1003", 100, "不想要了", "user_1","s1")
    assert r["code"] == "AMOUNT_EXCEEDS_LIMIT"
    con = tools.get_conn()
    assert con.execute("select count(*) from pending_confirm").fetchone()[0] == 0


def test_create_return_pending(db):
    r = tools.create_return("O1002", "user_1","s1")
    assert r["code"] == "PENDING_CONFIRM"
    assert r["data"]["confirm_token"]


def test_transfer_to_human(db):
    r = tools.transfer_to_human("O1001", "user_1", "用户要求")
    con = tools.get_conn() 
    assert r["code"] == "OK"
    assert con.execute("select count(*) from audit_log where action='transfer_to_human'").fetchone()[0] == 1

        
def test_confirm_refund(db):
    r = tools.create_refund("O1006", 200, "不想要了", "user_1", "s1")
    token = r["data"]["confirm_token"]
    r2 = tools.confirm_action(token, "user_1", "s1")
    assert r2["code"] == "OK"
    con = tools.get_conn()
    assert con.execute("select count(*) from refunds").fetchone()[0] == 1
    assert con.execute("select used from pending_confirm where token=?", (token,)).fetchone()[0] == 1


def test_confirm_replay(db):
    r = tools.create_refund("O1006", 200, "不想要了", "user_1", "s1")
    token = r["data"]["confirm_token"]
    tools.confirm_action(token, "user_1", "s1")
    r2 = tools.confirm_action(token, "user_1", "s1")
    assert r2["code"] == "IDEMPOTENT_REPLAY"
    con = tools.get_conn()
    assert con.execute("select count(*) from refunds").fetchone()[0] == 1


def test_confirm_expired(db):
    import datetime as dt
    r = tools.create_refund("O1006", 200, "不想要了", "user_1", "s1")
    token = r["data"]["confirm_token"]
    con = tools.get_conn()
    con.execute("update pending_confirm set expires_at=? where token=?",
                ((dt.datetime.now(dt.timezone.utc) - dt.timedelta(seconds=1)).isoformat(), token))
    con.commit()
    assert tools.confirm_action(token, "user_1", "s1")["code"] == "CONFIRM_EXPIRED"