from pathlib import Path
import ast, re
p=Path('main.py'); text=p.read_text(encoding='utf-8'); tree=ast.parse(text)
methods=[n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef)]
findings=[]

def add(sev,area,title,detail): findings.append((sev,area,title,detail))
required={'checkout','add_purchase','add_expense','add_maintenance','add_transfer','delete_operation_record','edit_operation_record_ui','ui_balance_reconciliation','ui_financial_position','ui_reports','show_p_and_l_statement','show_cash_reconciliation','_post_journal_entry','_post_operation_journal_from_row','_void_journals_for_record','open_pay_debt_ui','ui_internal_transfers'}
missing=required-{m.name for m in methods}
if missing:add('CRITICAL','Coverage','Missing required operation methods',str(sorted(missing)))
checks={
 'balanced journal guard':'if not normalized or abs(debit_total - credit_total) > 0.005',
 'foreign keys':'PRAGMA foreign_keys = ON',
 'WAL':'PRAGMA journal_mode = WAL',
 'busy timeout':'PRAGMA busy_timeout = 30000',
 'purchase AP guard':'self._ledger_account_for_payment(funding_source) == "AP"',
 'purchase deletion AP guard':'self._ledger_account_for_payment(row[4]) == "AP"',
 'active report filter':"COALESCE(je.status,'active')='active'",
 'password hashing':'pbkdf2_hmac',
 'startup backup':'_backup_existing_database',
 'BANK/CLIQ detail':'CLIQ (تفصيل ضمن BANK)',
}
for name,snip in checks.items():
 if snip not in text:add('HIGH','Control',f'Missing control: {name}',snip)
# Unsafe SQL interpolation: flag execute f-strings except known table/column identifiers, not values.
for n in ast.walk(tree):
 if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr=='execute' and n.args:
  q=n.args[0]
  if isinstance(q,ast.JoinedStr):
   vals=[]
   for v in q.values:
    if isinstance(v,ast.FormattedValue): vals.append(ast.unparse(v.value))
   if vals and not any(x in {'table','date_column','source_expr','where','clause'} for x in vals):
    add('MEDIUM','Security',f'Interpolated SQL expression at line {n.lineno}',', '.join(vals))
# duplicate method names per class
for c in [n for n in tree.body if isinstance(n,ast.ClassDef)]:
 names=[n.name for n in c.body if isinstance(n,ast.FunctionDef)]
 dup={x for x in names if names.count(x)>1}
 if dup:add('MEDIUM','Maintainability',f'Duplicate methods in {c.name}',str(sorted(dup)))
# basic role guard inventory
role_guards=[n.lineno for n in ast.walk(tree) if isinstance(n,ast.Compare) and 'current_role' in ast.unparse(n)]
print(f'METHODS={len(methods)} ROLE_GUARDS={len(role_guards)}')
print(f'FINDINGS={len(findings)}')
for x in findings:print(' | '.join(x))
Path('FULL_STATIC_AUDIT_V139.txt').write_text('\n'.join([f'METHODS={len(methods)} ROLE_GUARDS={len(role_guards)}',f'FINDINGS={len(findings)}']+[ ' | '.join(x) for x in findings])+'\n',encoding='utf-8')
