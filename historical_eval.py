"""Independent historical evaluation; never writes paper_state.json."""
import json
import math
import pandas as pd
from backtest import backtest
from paper_bot import TICKERS, recover_quotes, validate_sessions

def compare(data, sessions):
    result=backtest(data,sessions)
    m=result['metrics']
    orders=result['state']['orders']
    m['simulated_costs']=sum(o['qty']*o['price']*.001 for o in orders)
    m['win_rate_pct']=100*m['wins']/m['closed'] if m['closed'] else None
    m['cash_baseline_pct']=0.
    # Buy and hold BOVA11, integer shares, same starting cash and entry fee.
    entry=float(data['BOVA11.SA'].loc[sessions[0],'Open'])
    close=float(data['BOVA11.SA'].loc[sessions[-1],'Close'])
    qty=int(500/(entry*1.001))
    m['bova_buy_hold_pct']=100*((500-qty*entry*1.001+qty*close)/500-1)
    m['excess_vs_bova_pp']=m['return_pct']-m['bova_buy_hold_pct']
    m['open_position']=result['state']['position']
    return result

def run(end):
    import exchange_calendars as xc
    import yfinance as yf
    end=pd.Timestamp(end).normalize()
    if end>=pd.Timestamp.now(tz='America/Sao_Paulo').tz_localize(None).normalize():
        raise ValueError('Use completed historical dates')
    cal=xc.get_calendar('BVMF')
    start=end-pd.DateOffset(months=24)
    warmup=start-pd.DateOffset(years=2)
    sessions=cal.sessions_in_range(start,end).tz_localize(None)
    required=cal.sessions_in_range(warmup,end).tz_localize(None)
    data={}
    for t in TICKERS:
        d=yf.Ticker(t).history(start=str(warmup.date()),end=str((end+pd.Timedelta(days=1)).date()),auto_adjust=False)
        if d.empty: raise RuntimeError('Sem dados: '+t)
        d.index=d.index.tz_localize(None).normalize()
        d=d.loc[~d.index.duplicated(keep='last')].sort_index()
        data[t]=recover_quotes(t,d,required)
    validate_sessions(data,required)
    for t,d in data.items():
        if not d.loc[required,['Open','Close','Volume']].apply(lambda x:x.map(math.isfinite)).all().all():
            raise RuntimeError('Dados invalidos: '+t)
        data[t]=d.loc[required]
    results={}
    for months in (12,24):
        period=sessions[sessions>=end-pd.DateOffset(months=months)]
        results[str(months)]=compare(data,period)
    return results

if __name__=='__main__':
    import argparse
    from pathlib import Path
    p=argparse.ArgumentParser()
    p.add_argument('--end',required=True)
    args=p.parse_args()
    results=run(args.end)
    Path('historical_results.json').write_text(json.dumps(results,indent=2,allow_nan=False))
    print(json.dumps({k:v['metrics'] for k,v in results.items()},indent=2,allow_nan=False))
