"""Walk-forward paper simulation, separate from live paper state."""
import json
import pandas as pd
from paper_bot import step, validate_sessions
from paper_report import metrics

def backtest(data, sessions):
    sessions=pd.DatetimeIndex(sessions)
    if sessions.empty or not sessions.is_monotonic_increasing or sessions.has_duplicates:
        raise ValueError('Invalid evaluation sessions')
    validate_sessions(data,sessions)
    s={'cash':500.,'position':None,'pending':None,'history':[],'orders':[],'peak':500.,'halt':False}
    for day in sessions:
        step(s,{t:d.loc[:day].copy() for t,d in data.items()},day)
    return {'start':str(sessions[0].date()),'end':str(sessions[-1].date()),'sessions':len(sessions),'metrics':metrics(s),'state':s}

if __name__=='__main__':
    import argparse
    import exchange_calendars as xc
    import yfinance as yf
    from paper_bot import TICKERS
    p=argparse.ArgumentParser()
    p.add_argument('--start',required=True)
    p.add_argument('--end',required=True)
    args=p.parse_args()
    start,end=pd.Timestamp(args.start),pd.Timestamp(args.end)
    if end>=pd.Timestamp.now(tz='America/Sao_Paulo').tz_localize(None).normalize():
        raise ValueError('Use completed historical dates')
    sessions=xc.get_calendar('BVMF').sessions_in_range(start,end).tz_localize(None)
    data={}
    for t in TICKERS:
        d=yf.Ticker(t).history(start=str((start-pd.Timedelta(days=730)).date()),end=str((end+pd.Timedelta(days=1)).date()),auto_adjust=False)
        d.index=d.index.tz_localize(None).normalize()
        d=d.loc[~d.index.duplicated(keep='last')].sort_index()
        data[t]=d
    print(json.dumps(backtest(data,sessions),allow_nan=False))
