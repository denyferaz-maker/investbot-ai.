"""Read-only monitoring. No orders, no state writes."""
from datetime import date
from math import isfinite

def periods(s):
    h=s.get('history',[])
    if len(h)<2: return {}
    event=s.get('capital_migration_v76',{})
    end=date.fromisoformat(h[-1]['date'])
    def calc(rows):
        if len(rows)<2: return None
        factor=1.
        for a,b in zip(rows,rows[1:]):
            flow=float(event.get('amount',0)) if a['date']<=event.get('after_date','')<b['date'] else 0.
            base=float(a['equity'])+flow
            if base<=0: return None
            factor*=float(b['equity'])/base
        return (factor-1)*100
    out={}
    for name,match in [('Diário',lambda d:d==end),('Semana',lambda d:d.isocalendar()[:2]==end.isocalendar()[:2]),('Mês',lambda d:(d.year,d.month)==(end.year,end.month))]:
        i=next(i for i,r in enumerate(h) if match(date.fromisoformat(r['date'])))
        out[name]=calc(h[max(0,i-1):])
    return out

def lines(s,cache=None,rates=None):
    h=s.get('history',[])
    if not h: return ['Monitoramento 7.8: sem histórico']
    out=['Monitoramento 7.8 | estratégia operacional preservada']
    for name,v in periods(s).items():
        out.append(f'{name} (histórico disponível, sem aporte): '+('N/D' if v is None else f'{v:+.2f}%'))
    start,end=h[0]['date'],h[-1]['date']
    prices=(cache or {}).get('BOVA11.SA',{})
    try:
        a,b=float(prices[start]['Close']),float(prices[end]['Close'])
        if not all(isfinite(x) and x>0 for x in (a,b)): raise ValueError()
        out.append(f'BOVA11 (preço, sem proventos): {(b/a-1)*100:+.2f}%')
    except (KeyError,TypeError,ValueError): out.append('BOVA11: N/D (cobertura insuficiente)')
    days=[r['date'] for r in h[1:]]
    if days and rates and all(d in rates and isfinite(rates[d]) and rates[d]>=0 for d in days):
        factor=1.; interest=0.; event=s.get('capital_migration_v76',{})
        for a,b in zip(h,h[1:]):
            flow=float(event.get('amount',0)) if a['date']<=event.get('after_date','')<b['date'] else 0.
            rate=rates[b['date']]/100
            factor*=1+rate
            interest+=(float(a.get('cash',0))+flow)*rate
        out.extend([f'CDI bruto (sessões registradas): {(factor-1)*100:+.2f}%',f'Caixa: juros hipotéticos brutos simples R$ {interest:.2f} (não creditados)'])
    else: out.append('CDI e juros hipotéticos: N/D (dados não confirmados)')
    return out

def fetch_rates(s):
    import json, urllib.request, urllib.parse
    h=s.get('history',[])
    if len(h)<2:return {}
    q=urllib.parse.urlencode({'formato':'json','dataInicial':date.fromisoformat(h[0]['date']).strftime('%d/%m/%Y'),'dataFinal':date.fromisoformat(h[-1]['date']).strftime('%d/%m/%Y')})
    try:
        with urllib.request.urlopen('https://api.bcb.gov.br/dados/serie/bcdata.sgs.12/dados?'+q,timeout=8) as r: raw=json.load(r)
        from datetime import datetime
        return {datetime.strptime(x['data'],'%d/%m/%Y').date().isoformat():float(x['valor']) for x in raw}
    except Exception:return {}
