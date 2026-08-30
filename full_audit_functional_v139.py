import datetime
import importlib.util
import tempfile
from pathlib import Path

source = Path(__file__).with_name('main.py')
spec = importlib.util.spec_from_file_location('tcj_full_audit', source)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
root = Path(tempfile.mkdtemp(prefix='tcj_full_audit_'))
mod.DB_NAME = str(root / 'audit.db')

db = mod.Database()

class Stub:
    current_user = 'audit'
    def __init__(self, db): self.db = db
    _post_operation_journal_from_row = mod.TrendCenterApp._post_operation_journal_from_row
    _void_journals_for_record = mod.TrendCenterApp._void_journals_for_record
    _post_journal_entry = mod.TrendCenterApp._post_journal_entry
    _journal_source_types_for_table = mod.TrendCenterApp._journal_source_types_for_table
    _ledger_account_for_payment = mod.TrendCenterApp._ledger_account_for_payment
    _legacy_account = mod.Database._legacy_account

app = Stub(db)
date, time = '2026-08-25', '10:00:00'

def active(account):
    return float(db.cursor.execute("""SELECT COALESCE(SUM(jl.debit-jl.credit),0)
        FROM journal_lines jl JOIN journal_entries je ON je.id=jl.entry_id
        WHERE COALESCE(je.status,'active')='active' AND jl.account_code=?""", (account,)).fetchone()[0] or 0)

def balanced():
    debit, credit = db.cursor.execute("SELECT COALESCE(SUM(debit),0),COALESCE(SUM(credit),0) FROM journal_lines").fetchone()
    assert abs(float(debit)-float(credit)) < 0.005, (debit, credit)

def reverse(table, rid):
    app._void_journals_for_record(table, rid, 'audit reversal')
    db.conn.commit()
    balanced()

# Sale: revenue and COGS.
db.cursor.execute("INSERT INTO products(code,name,buy_price,sell_price,stock) VALUES('P', 'Product', 2, 5, 10)")
db.cursor.execute("INSERT INTO sales(code,name,qty,price,total,buy_cost,date,time,user,customer_phone,payment_method,source_id) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)", ('P','Product',2,5,10,4,date,time,'audit','079','Cash','sale-audit-1'))
sale_id = db.cursor.lastrowid
app._post_operation_journal_from_row('sales', sale_id); db.conn.commit()
assert active('SALES_REVENUE') == -10 and active('COGS') == 4 and active('INVENTORY') == -4
reverse('sales', sale_id); assert abs(active('SALES_REVENUE')) < .005

# Maintenance: revenue and separate maintenance cost.
db.cursor.execute("INSERT INTO maintenance(device_name,repair_desc,client_name,client_phone,revenue,internal_cost,date,time,user,payment_method,source_id) VALUES(?,?,?,?,?,?,?,?,?,?,?)", ('Phone','Repair','Client','079',20,3,date,time,'audit','Cash','maintenance-audit-1'))
maint_id = db.cursor.lastrowid
app._post_operation_journal_from_row('maintenance', maint_id); db.conn.commit()
assert active('SERVICE_REVENUE') == -20 and active('MAINTENANCE_COGS') == 3 and active('MAINTENANCE_INVENTORY') == -3
reverse('maintenance', maint_id); assert abs(active('SERVICE_REVENUE')) < .005

# Cash purchase with a supplier name: no AP balance.
db.cursor.execute("INSERT INTO purchases(code,name,qty,cost,supplier,date,time,description,user,funding_source,source_id) VALUES(?,?,?,?,?,?,?,?,?,?,?)", ('P','Product',2,2,'Named supplier',date,time,'cash','audit','صندوق المحل (نقدي)','purchase-audit-cash'))
purchase_cash_id = db.cursor.lastrowid
app._post_operation_journal_from_row('purchases', purchase_cash_id); db.conn.commit()
assert active('CASH') == -4 and active('AP') == 0
reverse('purchases', purchase_cash_id); assert abs(active('CASH')) < .005

# AP purchase: supplier debt and AP journal are distinct but balanced.
db.cursor.execute("INSERT INTO suppliers(name,phone,balance) VALUES('AP Supplier','0792',4)")
db.cursor.execute("INSERT INTO purchases(code,name,qty,cost,supplier,date,time,description,user,funding_source,source_id) VALUES(?,?,?,?,?,?,?,?,?,?,?)", ('P','Product',2,2,'AP Supplier',date,time,'credit','audit','ذمم موردين (بالدين)','purchase-audit-ap'))
purchase_ap_id = db.cursor.lastrowid
app._post_operation_journal_from_row('purchases', purchase_ap_id); db.conn.commit()
assert active('AP') == -4
reverse('purchases', purchase_ap_id); assert abs(active('AP')) < .005

# Expense: paid cash.
db.cursor.execute("INSERT INTO expenses(desc,amount,date,time,user,payment_source,status) VALUES(?,?,?,?,?,?,?)", ('Expense',7,date,time,'audit','Cash','paid'))
expense_id = db.cursor.lastrowid
app._post_operation_journal_from_row('expenses', expense_id); db.conn.commit()
assert active('EXPENSE') == 7 and active('CASH') == -7
reverse('expenses', expense_id); assert abs(active('EXPENSE')) < .005

# Transfer scenarios: exit, inbound, bill payment.
for kind, amount, commission, payment, expected in [
    ('خروج حوالة', 10, .5, 'Visa', ('VISA', 10, 'CASH', -9.5)),
    ('دخول حوالة', 10, .5, 'CLIQ', ('CASH', 10.5, 'BANK', -10)),
    ('دفع فاتورة', 10, .5, 'Visa', ('VISA', 10.5, 'BANK', -10)),
]:
    db.cursor.execute("INSERT INTO transfers(type,client_name,amount,commission,reference,date,time,user,payment_method) VALUES(?,?,?,?,?,?,?,?,?)", (kind,'Client',amount,commission,'R',date,time,'audit',payment))
    tid = db.cursor.lastrowid
    app._post_operation_journal_from_row('transfers', tid); db.conn.commit(); balanced()
    reverse('transfers', tid)

balanced()
print('FULL FUNCTIONAL AUDIT PASSED: sales, maintenance, cash/AP purchases, expenses, transfers, journal balance, and reversals')
