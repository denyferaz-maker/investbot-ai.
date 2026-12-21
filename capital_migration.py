"""One-time virtual contribution, never a trade."""
def migrate(s):
    if s.get('capital_migration_v76'): return False
    if float(s.get('initial_capital',500))!=500: raise ValueError('Unexpected capital')
    if s.get('position') or s.get('pending') or not s.get('history'): return False
    s['cash']+=500
    s['peak']+=500
    s['initial_capital']=1000.
    s['capital_migration_v76']={'amount':500.,'after_date':s['history'][-1]['date']}
    return True

def adjusted_previous(s):
    row=s['history'][-1]
    event=s.get('capital_migration_v76',{})
    return float(row['equity'])+(event.get('amount',0) if event and row['date']==event['after_date'] else 0)
