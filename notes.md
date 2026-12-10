## 2026-12-10（E1）

- 建成 8 张表 + 50 条 seed + 1 条测试，`pytest` 1 passed，`orders: 50`。
- 踩坑三条：
  1. WSL 没有 `python` 命令 → 测试里改用直接调用函数，不再起子进程；
  2. `init_db` 重复执行报 `table orders already exists` → 建库前 `unlink`；
  3. 测试连 `data/app.db` 会清空演示数据 → 改 `tmp_path` 隔离。
- 错题本：测试隔离、幂等两层（唯一索引 vs 结果表）、seed 固定边界样本。
- 明天：E2 三个读工具（`get_order` / `get_logistics` / `check_refund_eligibility`）+ 5 条单测。