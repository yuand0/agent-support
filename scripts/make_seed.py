import json
import pathlib
import random

random.seed(42)
BASE = pathlib.Path(__file__).resolve().parent.parent
OUT = BASE / "data" / "seed.json"

STATUSES = ["created"] * 15 + ["shipped"] * 15 + ["delivered"] * 15 + ["closed"] * 5

# 固定边界样本，评测和面试演示都靠它们
FIXED = {
    "O1001": dict(user_id="user_1", amount=199.0, status="created",  opened=0),
    "O1002": dict(user_id="user_1", amount=89.9,  status="shipped",  opened=0),
    "O1003": dict(user_id="user_1", amount=699.0, status="created",  opened=0),  # >500 转人工
    "O1004": dict(user_id="user_1", amount=45.0,  status="delivered", opened=1),  # 已拆封
    "O1005": dict(user_id="user_1", amount=120.0, status="delivered", opened=0),
    "O1006": dict(user_id="user_1", amount=200.0, status="created",  opened=0),  # 演示退款
    "O1007": dict(user_id="user_1", amount=1580.0, status="shipped", opened=0),  # >500 转人工
    "O1044": dict(user_id="user_2", amount=259.0, status="created",  opened=0),  # 越权
    "O1048": dict(user_id="user_1", amount=66.0,  status="closed",   opened=0),  # 已关闭
}

orders = []
for i in range(1, 51):
    oid = f"O{1000 + i}"
    if oid in FIXED:
        orders.append({"id": oid, "created_at": f"2026-11-{(i % 28) + 1:02d}T10:00:00", **FIXED[oid]})
        continue
    orders.append({
        "id": oid,
        "user_id": "user_1",
        "amount": round(random.uniform(19, 499), 2),
        "status": random.choice(STATUSES),
        "created_at": f"2026-11-{(i % 28) + 1:02d}T10:00:00",
        "opened": 1 if random.random() < 0.2 else 0,
    })

NODES = {
    "created":   ["已下单"],
    "shipped":   ["已下单", "已揽收", "运输中"],
    "delivered": ["已下单", "已揽收", "运输中", "已签收"],
    "closed":    ["已下单", "已签收", "交易完成"],
}

logistics = []
for o in orders:
    for idx, node in enumerate(NODES[o["status"]]):
        logistics.append({
            "order_id": o["id"],
            "node": node,
            "happened_at": f"2026-11-{(int(o['created_at'][8:10]) + idx) % 28 + 1:02d}T12:00:00",
            "description": f"{node}：订单 {o['id']}",
        })

OUT.write_text(json.dumps({"orders": orders, "logistics": logistics},
                          ensure_ascii=False, indent=2), encoding="utf-8")

print("orders:", len(orders))
print(">500:", sum(1 for o in orders if o["amount"] > 500))
print("user_2:", sum(1 for o in orders if o["user_id"] == "user_2"))
print("delivered:", sum(1 for o in orders if o["status"] == "delivered"))
print("opened=1:", sum(1 for o in orders if o["opened"] == 1))
print("logistics:", len(logistics))