import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pytest  # noqa: E402

from app import tools  # noqa: E402
from scripts.init_db import init_db  # noqa: E402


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