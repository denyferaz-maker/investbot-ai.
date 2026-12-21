"""Isolated 7.6 research; never deploys a strategy."""
import json
import pandas as pd
from strategy_eval import rank, CAPITAL
from paper_bot import step, features, validate_sessions
from paper_report import metrics

def hybrid(data, model, threshold, momentum):
    rows=rank(data,model)
    for r in rows:
        z=features(data[r['ticker']]).iloc[-1]
        r['eligible']=bool(r['eligible'] and r['score'] is not None and r['score']>=threshold and z.mom>momentum)
    return rows

def evaluate(data, days, config):
    s=dict(initial_capital=CAPITAL,cash=CAPITAL,peak=CAPITAL,position=None,pending=None,history=[],orders=[],halt=False)
    for day in days:
        step(s,{t:d.loc[:day] for t,d in data.items()},day,ranker=lambda d:hybrid(d,*config))
    m=metrics(s)
    m['score']=m['return_pct']-m['drawdown']
    return m

def baselines(data, days, cdi):
    d=data['BOVA11.SA']
    entry=float(d.loc[days[0],'Open'])
    qty=int(CAPITAL/(entry*1.001))
    bova=100*((CAPITAL-qty*entry*1.001+qty*float(d.loc[days[-1],'Close']))/CAPITAL-1)
    rates=cdi.reindex(days)
    if rates.isna().any() or not rates.map(lambda x: float('-inf')<x<float('inf') and x>-100).all():
        raise ValueError('CDI incompleto ou invalido')
    return dict(bova11_pct=bova,cdi_pct=100*((1+rates/100).prod()-1),cash_pct=0.)

def compare(data, days, cdi):
    validate_sessions(data,days)
    split=len(days)//2
    if split<100: raise ValueError('Insufficient sessions')
    configs=[(m,t,p) for m in ('rf','gradient') for t in (.55,.60) for p in (0.,.02)]
    development=[dict(config=c,metrics=evaluate(data,days[:split],c)) for c in configs]
    winner=max(development,key=lambda x:x['metrics']['score'])['config']
    return dict(capital=CAPITAL,development=development,selected=winner,holdout=evaluate(data,days[split:],winner),benchmarks=baselines(data,days[split:],cdi),development_benchmarks=baselines(data,days[:split],cdi),holdout_start=str(days[split].date()),automatic_deployment=False)

def run(end):
    import exchange_calendars as xc
    import yfinance as yf
    from paper_bot import TICKERS,recover_quotes
    end=pd.Timestamp(end).normalize()
    if end>=pd.Timestamp.now(tz='America/Sao_Paulo').tz_localize(None).normalize(): raise ValueError('Completed dates only')
    cal=xc.get_calendar('BVMF')
    start=end-pd.DateOffset(months=24)
    warm=start-pd.DateOffset(years=2)
    days=cal.sessions_in_range(start,end).tz_localize(None)
    required=cal.sessions_in_range(warm,end).tz_localize(None)
    data={}
    for t in TICKERS:
        d=yf.Ticker(t).history(start=str(warm.date()),end=str((end+pd.Timedelta(days=1)).date()),auto_adjust=False)
        if d.empty: raise RuntimeError('Sem dados: '+t)
        d.index=d.index.tz_localize(None).normalize()
        d=d.loc[~d.index.duplicated(keep='last')].sort_index()
        data[t]=recover_quotes(t,d,required).loc[required]
    validate_sessions(data,required)
    url='https://api.bcb.gov.br/dados/serie/bcdata.sgs.12/dados?formato=json&dataInicial='+start.strftime('%d/%m/%Y')+'&dataFinal='+end.strftime('%d/%m/%Y')
    raw=pd.read_json(url)
    cdi=pd.Series(pd.to_numeric(raw.valor).values,index=pd.to_datetime(raw.data,format='%d/%m/%Y'))
    return compare(data,days,cdi)

if __name__=='__main__':
    import argparse
    from pathlib import Path
    p=argparse.ArgumentParser()
    p.add_argument('--end',required=True)
    output=json.dumps(run(p.parse_args().end),indent=2,allow_nan=False)
    Path('hybrid_results.json').write_text(output)
    print(output)
