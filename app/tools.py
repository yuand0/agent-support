import sqlite3
import json
import uuid
from datetime import datetime, timedelta, timezone

from app.codes import Codes
from app.db.conn import get_conn
from datetime import datetime, timezone

AMOUNT_LIMIT = 500.0
TTL_MINUTES = 10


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



def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _eligibility(row):
    """返回 (eligible, code, reason, needs_human)"""
    if row["status"] == "closed":
        return False, Codes.ORDER_STATUS_CONFLICT, "订单已关闭，无法退款", False
    if row["status"] == "delivered" and row["opened"]:
        return False, Codes.POLICY_NO_RETURN_OPENED, "商品已拆封，不支持无理由退货", False
    if row["amount"] > AMOUNT_LIMIT:
        return False, Codes.AMOUNT_EXCEEDS_LIMIT, "退款金额超过 500 元，需转人工处理", True
    return True, Codes.ELIGIBLE, "符合退款条件", False


def _make_pending(con, action: str, payload: dict, user_id: str,
                  session_id: str) -> tuple[str, str]:
    token = uuid.uuid4().hex
    expires_at = (datetime.now(timezone.utc) + timedelta(minutes=TTL_MINUTES)).isoformat()
    con.execute(
        "INSERT INTO pending_confirm(token, session_id, user_id, action, "
        "payload_json, expires_at, used) VALUES(?,?,?,?,?,?,0)",
        (token, session_id, user_id, action,
         json.dumps(payload, ensure_ascii=False), expires_at),
    )
    con.commit()
    return token, expires_at


def create_refund(order_id: str, amount: float, reason: str, user_id: str,
                  session_id: str) -> dict:
    if not _valid_args(order_id, user_id):
        return _err(Codes.INVALID_ARG, 400, "参数不合法")
    if not isinstance(amount, (int, float)) or amount <= 0:
        return _err(Codes.INVALID_ARG, 400, "退款金额不合法")
    if not reason or not reason.strip() or len(reason) > 200:
        return _err(Codes.INVALID_ARG, 400, "退款原因不合法")

    con = get_conn()
    try:
        row, err = _load_owned_order(con, order_id, user_id)
        if err:
            return err
        eligible, code, msg, _ = _eligibility(row)
        if not eligible:
            return _err(code, 409, msg)
        if amount > row["amount"]:
            return _err(Codes.INVALID_ARG, 400, "退款金额不能超过订单金额")

        token, expires_at = _make_pending(
            con, "refund",
            {"order_id": order_id, "user_id": user_id,
             "amount": round(float(amount), 2), "reason": reason.strip()},
            user_id, session_id,
        )
        return {
            "code": Codes.PENDING_CONFIRM.value,
            "http": 202,
            "data": {
                "confirm_token": token,
                "summary": f"订单 {order_id} 退款 ¥{amount:g}，3 天原路返回",
                "expires_at": expires_at,
            },
        }
    finally:
        con.close()


def create_return(order_id: str, user_id: str, session_id: str) -> dict:
    if not _valid_args(order_id, user_id):
        return _err(Codes.INVALID_ARG, 400, "参数不合法")
    con = get_conn()
    try:
        row, err = _load_owned_order(con, order_id, user_id)
        if err:
            return err
        eligible, code, msg, _ = _eligibility(row)
        if not eligible:
            return _err(code, 409, msg)

        token, expires_at = _make_pending(
            con, "return", {"order_id": order_id, "user_id": user_id},
            user_id, session_id,
        )
        return {
            "code": Codes.PENDING_CONFIRM.value,
            "http": 202,
            "data": {
                "confirm_token": token,
                "summary": f"订单 {order_id} 申请退货，确认后提交",
                "expires_at": expires_at,
            },
        }
    finally:
        con.close()


def transfer_to_human(order_id: str, user_id: str, reason: str) -> dict:
    if not _valid_args(order_id, user_id):
        return _err(Codes.INVALID_ARG, 400, "参数不合法")
    if not reason or not reason.strip() or len(reason) > 200:
        return _err(Codes.INVALID_ARG, 400, "转人工原因不合法")
    con = get_conn()
    try:
        row, err = _load_owned_order(con, order_id, user_id)
        if err:
            return err
        ticket_id = "T" + uuid.uuid4().hex[:8]
        con.execute(
            "INSERT INTO audit_log(trace_id, user_id, action, order_id, amount, code, created_at) "
            "VALUES(?,?,?,?,?,?,?)",
            ("", user_id, "transfer_to_human", order_id, 0.0,
             Codes.NEED_HUMAN.value, _now()),
        )
        con.commit()
        return _ok({"ticket_id": ticket_id})
    finally:
        con.close()


def confirm_action(token: str, user_id: str, session_id: str) -> dict:
    con = get_conn()
    try:
        con.execute("BEGIN IMMEDIATE")
        p = con.execute(
            "SELECT * FROM pending_confirm WHERE token = ?", (token,)
        ).fetchone()
        if p is None:
            con.rollback()
            return _err(Codes.CONFIRM_INVALID, 404, "确认令牌无效")
        if p["user_id"] != user_id or p["session_id"] != session_id:
            con.rollback()
            return _err(Codes.CONFIRM_INVALID, 403, "确认令牌不属于当前会话")

        if p["used"]:
            con.rollback()
            row = con.execute(
                "SELECT action, result_json FROM idempotency WHERE key = ?", (token,)
            ).fetchone()
            if row:
                return {
                    "code": Codes.IDEMPOTENT_REPLAY.value,
                    "http": 200,
                    "data": json.loads(row["result_json"]),
                }
            return _err(Codes.CONFIRM_INVALID, 409, "令牌已使用")

        if datetime.fromisoformat(p["expires_at"]) <= datetime.now(timezone.utc):
            con.execute("UPDATE pending_confirm SET used = 1 WHERE token = ?", (token,))
            con.commit()
            return _err(Codes.CONFIRM_EXPIRED, 410, "确认令牌已过期")

        payload = json.loads(p["payload_json"])
        row, err = _load_owned_order(con, payload["order_id"], user_id)
        if err:
            con.rollback()
            return err

        if p["action"] in ("refund", "return"):
            eligible, code, msg, _ = _eligibility(row)
            if not eligible:
                con.execute("UPDATE pending_confirm SET used = 1 WHERE token = ?", (token,))
                con.commit()
                return _err(code, 409, msg)

        if p["action"] == "refund":
            amount = float(payload["amount"])
            if amount <= 0 or amount > row["amount"]:
                con.rollback()
                return _err(Codes.INVALID_ARG, 400, "退款金额不合法")
            refund_id = "R" + uuid.uuid4().hex[:10]
            con.execute(
                "INSERT INTO refunds(id,order_id,user_id,amount,reason,status,"
                "idempotency_key,created_at) VALUES(?,?,?,?,?,?,?,?)",
                (refund_id, payload["order_id"], user_id, amount,
                 payload.get("reason", ""), "succeeded", token, _now()),
            )
            result = {"refund_id": refund_id, "order_id": payload["order_id"],
                      "amount": amount, "status": "succeeded"}
        elif p["action"] == "return":
            return_id = "RT" + uuid.uuid4().hex[:10]
            con.execute(
                "INSERT INTO returns(id,order_id,user_id,status,idempotency_key,created_at) "
                "VALUES(?,?,?,?,?,?)",
                (return_id, payload["order_id"], user_id, "applied", token, _now()),
            )
            result = {"return_id": return_id, "order_id": payload["order_id"],
                      "status": "applied"}
        else:
            con.rollback()
            return _err(Codes.SYSTEM_ERROR, 500, "未知操作")

        con.execute(
            "INSERT INTO idempotency(key,action,result_json,created_at) VALUES(?,?,?,?)",
            (token, p["action"], json.dumps(result, ensure_ascii=False), _now()),
        )
        con.execute("UPDATE pending_confirm SET used = 1 WHERE token = ?", (token,))
        con.execute(
            "INSERT INTO audit_log(trace_id,user_id,action,order_id,amount,code,created_at) "
            "VALUES(?,?,?,?,?,?,?)",
            ("", user_id, p["action"], payload["order_id"],
             float(payload.get("amount", 0.0)), Codes.OK.value, _now()),
        )
        con.commit()
        return _ok(result)
    except Exception as e:
        con.rollback()
        return _err(Codes.SYSTEM_ERROR, 500, f"确认失败: {e}")
    finally:
        con.close()