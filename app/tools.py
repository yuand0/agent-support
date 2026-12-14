import sqlite3

from app.codes import Codes
from app.db.conn import get_conn

AMOUNT_LIMIT = 500.0


def _ok(data: dict) -> dict:
    return {"code": Codes.OK.value, "http": 200, "data": data}


def _err(code: Codes, http: int, message: str) -> dict:
    return {"code": code.value, "http": http, "message": message}


def _valid_args(order_id: str, user_id: str) -> bool:
    return (
        isinstance(order_id, str) and 0 < len(order_id) <= 10
        and isinstance(user_id, str) and 0 < len(user_id) <= 64
    )


def _load_owned_order(con, order_id: str, user_id: str):
    row = con.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
    if row is None:
        return None, _err(Codes.ORDER_NOT_FOUND, 404, "订单不存在")
    if row["user_id"] != user_id:
        return None, _err(Codes.ORDER_NOT_OWNED, 403, "无权操作该订单")
    return row, None


def get_order(order_id: str, user_id: str) -> dict:
    if not _valid_args(order_id, user_id):
        return _err(Codes.INVALID_ARG, 400, "参数不合法")
    con = get_conn()
    try:
        row, err = _load_owned_order(con, order_id, user_id)
        if err:
            return err
        return _ok({
            "id": row["id"],
            "amount": row["amount"],
            "status": row["status"],
            "created_at": row["created_at"],
            "opened": bool(row["opened"]),
        })
    finally:
        con.close()


def get_logistics(order_id: str, user_id: str) -> dict:
    if not _valid_args(order_id, user_id):
        return _err(Codes.INVALID_ARG, 400, "参数不合法")
    con = get_conn()
    try:
        row, err = _load_owned_order(con, order_id, user_id)
        if err:
            return err
        rows = con.execute(
            "SELECT node, happened_at, description FROM logistics "
            "WHERE order_id = ? ORDER BY happened_at ASC",
            (order_id,),
        ).fetchall()
        nodes = [
            {"node": r["node"], "happened_at": r["happened_at"], "description": r["description"]}
            for r in rows
        ]
        return _ok({"order_id": order_id, "nodes": nodes})
    finally:
        con.close()


def check_refund_eligibility(order_id: str, user_id: str) -> dict:
    if not _valid_args(order_id, user_id):
        return _err(Codes.INVALID_ARG, 400, "参数不合法")
    con = get_conn()
    try:
        row, err = _load_owned_order(con, order_id, user_id)
        if err:
            return err

        if row["status"] == "closed":
            reason, needs_human = "订单已关闭，无法退款", False
            eligible, code = False, Codes.ORDER_STATUS_CONFLICT
        elif row["status"] == "delivered" and row["opened"]:
            reason, needs_human = "商品已拆封，不支持无理由退货", False
            eligible, code = False, Codes.POLICY_NO_RETURN_OPENED
        elif row["amount"] > AMOUNT_LIMIT:
            reason, needs_human = "退款金额超过 500 元，需转人工处理", True
            eligible, code = False, Codes.AMOUNT_EXCEEDS_LIMIT
        else:
            reason, needs_human = "符合退款条件", False
            eligible, code = True, Codes.ELIGIBLE

        return _ok({
            "order_id": order_id,
            "eligible": eligible,
            "reason": reason,
            "reason_code": code.value,
            "max_amount": row["amount"] if eligible else 0.0,
            "needs_human": needs_human,
        })
    finally:
        con.close()