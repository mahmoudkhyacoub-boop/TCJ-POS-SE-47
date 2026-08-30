import importlib.util
import sqlite3
import tempfile
from pathlib import Path

ROOT = Path(__file__).parent
spec = importlib.util.spec_from_file_location("tcj_schema_audit", ROOT / "main.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
root = Path(tempfile.mkdtemp(prefix="tcj_schema_audit_"))
mod.DB_NAME = str(root / "audit.db")
db = mod.Database()
conn = db.conn
cur = conn.cursor()

required = {
    "users", "products", "customers", "sales", "expenses", "purchases",
    "maintenance", "transfers", "suppliers", "customer_debts", "supplier_debts",
    "debt_payments", "internal_transfers", "balance_reconciliations",
    "financial_cycles", "financial_position_snapshots", "journal_entries",
    "journal_lines", "inventory_adjustments", "service_register_orders",
    "service_register_technicians", "service_register_audit", "audit_logs", "settings",
}
actual = {row[0] for row in cur.execute("SELECT name FROM sqlite_master WHERE type='table'")}
assert required <= actual, sorted(required - actual)

fk = cur.execute("PRAGMA foreign_keys").fetchone()[0]
assert fk == 1
journal_sql = cur.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='journal_lines'").fetchone()[0]
assert "CHECK(debit >= 0)" in journal_sql
assert "CHECK((debit > 0 AND credit = 0)" in journal_sql
assert cur.execute("PRAGMA journal_mode").fetchone()[0].lower() == "wal"
assert cur.execute("PRAGMA busy_timeout").fetchone()[0] == 30000

indexes = {row[1] for row in cur.execute("SELECT type, name FROM sqlite_master WHERE type='index'")}
for expected in ("idx_sales_date", "idx_journal_entries_source", "idx_journal_lines_account", "idx_debt_payments_id"):
    assert expected in indexes, expected

print("SCHEMA TABLES=", len(actual))
print("FOREIGN_KEYS=ON")
print("JOURNAL_CHECKS=present")
print("WAL=", cur.execute("PRAGMA journal_mode").fetchone()[0])
print("BUSY_TIMEOUT=", cur.execute("PRAGMA busy_timeout").fetchone()[0])
print("INDEXES=", len(indexes))
print("SCHEMA_AUDIT=PASS")
conn.close()
