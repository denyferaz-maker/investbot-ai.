"""Research only. No writes to daily paper portfolio."""
import json
import pandas as pd
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from paper_bot import features, rank_assets, step, validate_sessions, TICKERS, recover_quotes
from paper_report import metrics

CAPITAL=1000.
NAMES=('rf','gradient','logistic','trend','momentum','reversal')

def rank(data,name):
    if name=='rf': return rank_assets(data)
    rows=[]
    for t,d in data.items():
        x=features(d); z=x.iloc[-1]
        score=None
        if not z.isna().any():
            if name in ('gradient','logistic'):
                future=d.Open.shift(-6)/d.Open.shift(-1)-1
                train=x.assign(y=(future>.002).astype(int)).loc[future.notna()].dropna()
                if len(train)>=100 and train.y.nunique()==2:
                    model=GradientBoostingClassifier(n_estimators=50,max_depth=2,random_state=42) if name=='gradient' else make_pipeline(StandardScaler(),LogisticRegression(max_iter=500))
                    model.fit(train[x.columns],train.y)
                    score=float(model.predict_proba(x.iloc[[-1]])[0,1])
                eligible=score is not None and score>=.55 and z.trend>0 and z.mom>0
            else:
                signal={'trend':z.trend,'momentum':z.mom,'reversal':-z.short}[name]
                score=float(max(0,min(1,.5+signal)))
                eligible=signal>0 and (name!='reversal' or z.trend>0)
            eligible=bool(eligible and z.volume>=1 and z.vol<=.04)
        else: eligible=False
        rows.append(dict(ticker=t,score=score,eligible=eligible,reason='Filtros aprovados' if eligible else 'Filtros ou dados insuficientes'))
    return sorted(rows,key=lambda r:(r['score'] is not None,r['score'] or 0,r['ticker']),reverse=True)

def evaluate(data,days,name):
    validate_sessions(data,days)
    s=dict(initial_capital=CAPITAL,cash=CAPITAL,peak=CAPITAL,position=None,pending=None,history=[],orders=[],halt=False)
    for day in days:
        step(s,{t:d.loc[:day] for t,d in data.items()},day,ranker=lambda d:rank(d,name))
    m=metrics(s)
    m['costs']=sum(o['qty']*o['price']*.001 for o in s['orders'])
    m['score']=m['return_pct']-m['drawdown']
    return m

def compare(data,days):
    split=len(days)//2
    if split<100: raise ValueError('Insufficient sessions')
    development={n:evaluate(data,days[:split],n) for n in NAMES}
    # Freeze choice before evaluating holdout. No automatic deployment.
    winner=max(NAMES,key=lambda n:development[n]['score'])
    holdout={n:evaluate(data,days[split:],n) for n in dict.fromkeys((winner,'rf'))}
    full=evaluate(data,days,winner)
    return dict(capital=CAPITAL,development=development,selected=winner,holdout=holdout,full_24m_retrospective=full,holdout_start=str(days[split].date()),automatic_deployment=False)

def run(end):
    import exchange_calendars as xc
    import yfinance as yf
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
    return compare(data,days)

if __name__=='__main__':
    import argparse
    from pathlib import Path
    p=argparse.ArgumentParser()
    p.add_argument('--end',required=True)
    result=run(p.parse_args().end)
    output=json.dumps(result,indent=2,allow_nan=False)
    Path('strategy_results.json').write_text(output)
    print(output)
