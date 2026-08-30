from pathlib import Path
import sqlite3

root = Path(__file__).parent
for db_path in sorted(root.glob('*.db')):
    conn = sqlite3.connect(str(db_path))
    cur = conn.cursor()
    tables = ['journal_entries','journal_lines','sales','purchases','maintenance','transfers','expenses','customer_debts','supplier_debts']
    print(f'=== {db_path.name} ===')
    for table in tables:
        try:
            print(f'{table}={cur.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]}')
        except sqlite3.Error as exc:
            print(f'{table}=ERROR:{exc}')
    unbalanced = cur.execute("""SELECT COUNT(*) FROM (
        SELECT entry_id FROM journal_lines GROUP BY entry_id
        HAVING ABS(SUM(debit)-SUM(credit)) > 0.005
    )""").fetchone()[0]
    orphan = cur.execute("""SELECT COUNT(*) FROM journal_lines l
        LEFT JOIN journal_entries e ON e.id=l.entry_id WHERE e.id IS NULL""").fetchone()[0]
    duplicate_active = cur.execute("""SELECT COUNT(*) FROM (
        SELECT source_type, source_id FROM journal_entries
        WHERE COALESCE(status,'active')='active'
        GROUP BY source_type, source_id HAVING COUNT(*) > 1
    )""").fetchone()[0]
    print(f'unbalanced_entries={unbalanced}')
    print(f'orphan_journal_lines={orphan}')
    print(f'duplicate_active_sources={duplicate_active}')
    conn.close()
