"""Research only: no portfolio files or broker integration."""
import json, math
import pandas as pd
from paper_bot import step, features, validate_sessions, recover_quotes, TICKERS
from strategy_eval import rank, CAPITAL
from hybrid_eval import baselines
from paper_report import metrics

UNIVERSE=tuple(TICKERS)+('BBAS3.SA','BBDC4.SA','WEGE3.SA','ABEV3.SA')
CONFIGS=[(stop,target,threshold) for stop in (.02,.03) for target in (.04,.06,.08) for threshold in (.55,.60)]

def regime(data):
    c=data['BOVA11.SA'].Close
    trend=c.rolling(20).mean().iloc[-1]/c.rolling(60).mean().iloc[-1]-1
    vol=c.pct_change().rolling(20).std().iloc[-1]
    if not math.isfinite(trend) or not math.isfinite(vol) or vol>.04: return 'risk_off'
    return 'bull' if trend>.01 else 'bear' if trend<-.01 else 'sideways'

def adaptive(data, threshold):
    mode=regime(data)
    rows=rank(data,'rf' if mode=='bull' else 'gradient')
    for r in rows:
        z=features(data[r['ticker']]).iloc[-1]
        r['eligible']=bool(mode in ('bull','sideways') and r['eligible'] and r['score'] is not None and r['score']>=threshold and z.vol<=.04 and z.mom>0)
    return rows

def evaluate(data,days,cdi,config,interest=True):
    stop,target,threshold=config
    if config not in CONFIGS: raise ValueError('Unsafe configuration')
    validate_sessions(data,days)
    rates=cdi.reindex(days)
    if rates.isna().any() or not rates.map(lambda x: math.isfinite(x) and x>=0).all(): raise ValueError('Invalid CDI')
    s=dict(initial_capital=CAPITAL,cash=CAPITAL,peak=CAPITAL,position=None,pending=None,history=[],orders=[],halt=False)
    accrued=0.
    modes={}
    for i,day in enumerate(days):
        view={t:d.loc[:day] for t,d in data.items()}
        # Credit only cash held overnight, before next opening execution.
        if interest and i:
            amount=s['cash']*float(rates.loc[day])/100
            s['cash']+=amount
            accrued+=amount
        mode=regime(view)
        modes[mode]=modes.get(mode,0)+1
        step(s,view,day,ranker=lambda d:adaptive(d,threshold))
        p=s['position']
        # Existing risk exits always win. Tighter stops only; never loosen 3%.
        if p and not s['pending']:
            close=float(view[p['ticker']].Close.iloc[-1])
            if close<=p['entry']*(1-stop) or close>=p['entry']*(1+target):
                s['pending']=dict(side='SELL',ticker=p['ticker'],reason='Research exit')
                s['history'][-1]['signal']=s['pending']
    m=metrics(s)
    m.update(interest=accrued,regimes=modes,costs=sum(o['qty']*o['price']*.001 for o in s['orders']))
    m['score']=m['return_pct']-m['drawdown']
    return m

def compare(data,days,cdi,end):
    # Fixed pre-holdout development, then nested retrospective horizons.
    end=pd.Timestamp(end)
    boundary=end-pd.DateOffset(months=36)
    dev=days[days<=boundary]
    if len(dev)<200: raise ValueError('Insufficient development')
    # Select without interest to avoid rewarding inactivity.
    results=[dict(config=c,metrics=evaluate(data,dev,cdi,c,False)) for c in CONFIGS]
    winner=max(results,key=lambda r:r['metrics']['score'])['config']
    windows={}
    for months in (12,24,36):
        test=days[days>end-pd.DateOffset(months=months)]
        windows[str(months)]=dict(start=str(test[0].date()),end=str(test[-1].date()),sessions=len(test),strategy=evaluate(data,test,cdi,winner),without_interest=evaluate(data,test,cdi,winner,False),benchmarks=baselines(data,test,cdi))
    return dict(capital=CAPITAL,selected=winner,development=results,windows=windows,automatic_deployment=False,overlapping_windows=True,previously_seen_history=True)

def run(end):
    import exchange_calendars as xc
    import yfinance as yf
    end=pd.Timestamp(end).normalize()
    if end>=pd.Timestamp.now(tz='America/Sao_Paulo').tz_localize(None).normalize(): raise ValueError('Completed dates only')
    start=end-pd.DateOffset(months=48)
    warm=start-pd.DateOffset(years=2)
    cal=xc.get_calendar('BVMF')
    days=cal.sessions_in_range(start,end).tz_localize(None)
    required=cal.sessions_in_range(warm,end).tz_localize(None)
    data={}
    for t in UNIVERSE:
        d=yf.Ticker(t).history(start=str(warm.date()),end=str((end+pd.Timedelta(days=1)).date()),auto_adjust=False)
        if d.empty: raise RuntimeError('Missing '+t)
        d.index=d.index.tz_localize(None).normalize()
        d=d.loc[~d.index.duplicated(keep='last')].sort_index()
        data[t]=recover_quotes(t,d,required).loc[required]
    validate_sessions(data,required)
    url='https://api.bcb.gov.br/dados/serie/bcdata.sgs.12/dados?formato=json&dataInicial='+start.strftime('%d/%m/%Y')+'&dataFinal='+end.strftime('%d/%m/%Y')
    raw=pd.read_json(url)
    cdi=pd.Series(pd.to_numeric(raw.valor).values,index=pd.to_datetime(raw.data,format='%d/%m/%Y'))
    return compare(data,days,cdi,end)

if __name__=='__main__':
    import argparse
    from pathlib import Path
    p=argparse.ArgumentParser()
    p.add_argument('--end',required=True)
    output=json.dumps(run(p.parse_args().end),indent=2,allow_nan=False)
    Path('adaptive_results.json').write_text(output)
    print(output)
