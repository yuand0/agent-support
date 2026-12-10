CREATE TABLE orders(
  id TEXT PRIMARY KEY, user_id TEXT NOT NULL, amount REAL NOT NULL,
  status TEXT NOT NULL, created_at TEXT NOT NULL, opened INTEGER DEFAULT 0);
CREATE TABLE logistics(
  id INTEGER PRIMARY KEY AUTOINCREMENT, order_id TEXT NOT NULL,
  node TEXT, happened_at TEXT, description TEXT);
CREATE TABLE refunds(
  id TEXT PRIMARY KEY, order_id TEXT, user_id TEXT, amount REAL,
  reason TEXT, status TEXT, idempotency_key TEXT UNIQUE, created_at TEXT);
CREATE TABLE returns(
  id TEXT PRIMARY KEY, order_id TEXT, user_id TEXT, status TEXT,
  idempotency_key TEXT UNIQUE, created_at TEXT);
CREATE TABLE pending_confirm(
  token TEXT PRIMARY KEY, session_id TEXT, user_id TEXT, action TEXT,
  payload_json TEXT, expires_at TEXT, used INTEGER DEFAULT 0);
CREATE TABLE idempotency(
  key TEXT PRIMARY KEY, action TEXT, result_json TEXT, created_at TEXT);
CREATE TABLE audit_log(
  id INTEGER PRIMARY KEY AUTOINCREMENT, trace_id TEXT, user_id TEXT,
  action TEXT, order_id TEXT, amount REAL, code TEXT, created_at TEXT);
CREATE TABLE sessions(
  session_id TEXT PRIMARY KEY, user_id TEXT, last_order_id TEXT, updated_at TEXT);

CREATE INDEX idx_orders_user ON orders(user_id);
CREATE INDEX idx_logistics_order ON logistics(order_id);
CREATE INDEX idx_audit_trace ON audit_log(trace_id);