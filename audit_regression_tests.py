import sqlite3, tempfile, datetime, importlib.util
from pathlib import Path
spec=importlib.util.spec_from_file_location("tcj",Path("main.py")); mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
root=Path(tempfile.mkdtemp(prefix="tcj_audit_")); mod.DB_NAME=str(root/"audit.db")
class AppStub:
 current_user="audit"
 def __init__(self,db): self.db=db
 _journal_source_types_for_table=mod.TrendCenterApp._journal_source_types_for_table
 _post_journal_entry=mod.TrendCenterApp._post_journal_entry
 _void_journals_for_record=mod.TrendCenterApp._void_journals_for_record
 _post_operation_journal_from_row=mod.TrendCenterApp._post_operation_journal_from_row
db=mod.Database(); app=AppStub(db); now=datetime.datetime.now(); date,time=now.strftime("%Y-%m-%d"),now.strftime("%H:%M:%S")
def active(code): return db.cursor.execute("SELECT COALESCE(SUM(jl.debit-jl.credit),0) FROM journal_lines jl JOIN journal_entries je ON je.id=jl.entry_id WHERE je.status=\"active\" AND jl.account_code=?",(code,)).fetchone()[0]
def balanced():
 d,c=db.cursor.execute("SELECT COALESCE(SUM(debit),0),COALESCE(SUM(credit),0) FROM journal_lines").fetchone(); assert abs(d-c)<.005,(d,c)
db.cursor.execute("INSERT INTO maintenance(device_name,repair_desc,client_name,client_phone,revenue,internal_cost,date,time,user,payment_method) VALUES(?,?,?,?,?,?,?,?,?,?)",("Phone","Repair","Client","",20,0,date,time,"audit","Cash")); mid=db.cursor.lastrowid
app._post_journal_entry("maintenance",str(mid),"test",[("CASH",20,0,"in"),("SERVICE_REVENUE",0,20,"rev")],date,time); db.conn.commit(); assert abs(active("SERVICE_REVENUE")+20)<.005
app._void_journals_for_record("maintenance",mid,"delete"); db.conn.commit(); assert abs(active("SERVICE_REVENUE"))<.005
db.cursor.execute("INSERT INTO transfers(type,client_name,client_phone,amount,commission,reference,date,time,user,payment_method) VALUES(?,?,?,?,?,?,?,?,?,?)",("خروج حوالة","Client","",10,.5,"R",date,time,"audit","Visa")); tid=db.cursor.lastrowid
app._post_journal_entry("managed",f"transfers:{tid}:202608230001","test",[("VISA",10,0,"in"),("CASH",0,9.5,"out"),("TRANSFER_REVENUE",0,.5,"fee")],date,time); db.conn.commit(); assert abs(active("TRANSFER_REVENUE")+.5)<.005
app._void_journals_for_record("transfers",tid,"delete"); db.conn.commit(); assert abs(active("TRANSFER_REVENUE"))<.005
balanced(); print("PASS: maintenance reversal"); print("PASS: managed transfer commission reversal"); print("PASS: journal balance")
