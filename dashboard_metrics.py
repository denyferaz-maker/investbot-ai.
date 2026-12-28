"""Read-only dashboard calculations. External capital is not profit."""
from math import isfinite
from datetime import date

def checked_history(s):
    rows=s.get('history',[])
    keys=[date.fromisoformat(r['date']) for r in rows]
    if keys!=sorted(set(keys)): raise ValueError('Datas do histórico fora de ordem ou duplicadas')
    for r in rows:
        v=float(r['equity'])
        if not isfinite(v) or v<0: raise ValueError('Patrimônio histórico inválido')
    return rows

def flow(s):
    event=s.get('capital_migration_v76',{})
    amount=float(event.get('amount',0))
    if not isfinite(amount) or amount<0: raise ValueError('Aporte inválido')
    after=date.fromisoformat(event['after_date']) if amount else None
    return amount,after

def flow_index(s):
    rows=checked_history(s)
    if not rows: return {}
    amount,after=flow(s)
    factor=100.
    out={rows[0]['date']:factor}
    for a,b in zip(rows, rows[1:]):
        start,end=date.fromisoformat(a['date']),date.fromisoformat(b['date'])
        applied=amount if after is not None and start<=after<end else 0.
        base=float(a['equity'])+applied
        if base<=0: raise ValueError('Base de retorno não positiva')
        factor*=float(b['equity'])/base
        out[b['date']]=factor
    return out

def dashboard_metrics(s):
    rows=checked_history(s)
    capital=float(s.get('initial_capital',500.))
    if not isfinite(capital) or capital<=0: raise ValueError('Capital aportado inválido')
    amount,after=flow(s)
    if rows:
        last=date.fromisoformat(rows[-1]['date'])
        equity=float(rows[-1]['equity'])+(amount if after==last else 0.)
    else:
        equity=capital
    index=flow_index(s)
    ret=(list(index.values())[-1]-100.) if len(index)>1 else None
    return dict(capital=capital,equity=equity,profit=equity-capital,return_pct=ret,
                index=index,contribution=amount,after_date=after.isoformat() if after else None)

def cdi_balance(s, rates):
    """Gross CDI on identical close dates and contributions; rates are decimal daily factors."""
    rows=checked_history(s)
    if not rows: raise ValueError('Sem histórico')
    first,last=date.fromisoformat(rows[0]['date']),date.fromisoformat(rows[-1]['date'])
    parsed={}
    for k,v in rates.items():
        d=date.fromisoformat(k)
        if first<d<=last:
            f=float(v)
            if not isfinite(f) or not 0<=f<=.01: raise ValueError('Taxa CDI inválida')
            parsed[d]=f
    expected={date.fromisoformat(r['date']) for r in rows[1:]}
    if not expected.issubset(parsed): raise ValueError('Faltam taxas nos pregões registrados')
    amount,after=flow(s)
    cash=float(rows[0]['equity'])
    pending=amount if after and first<=after<=last else 0.
    for d,r in sorted(parsed.items()):
        if pending and d>after:
            cash+=pending
            pending=0.
        cash*=1+r
    cash+=pending # A contribution after the final close does not earn interest yet.
    return cash
