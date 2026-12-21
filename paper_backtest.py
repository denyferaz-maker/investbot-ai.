"""Teste historico isolado; nunca grava paper_state.json."""
import json
import pandas as pd
import yfinance as yf
from paper_bot import TICKERS, step, validate_sessions
from paper_report import metrics

def backtest(data, sessions):
    validate_sessions(data,sessions)
    s={'cash':500.,'position':None,'pending':None,'history':[],'orders':[],'peak':500.,'halt':False}
    for day in sessions:
        step(s,{t:d.loc[:day].copy() for t,d in data.items()},day)
    return metrics(s)

if __name__=='__main__':
    import exchange_calendars as xc
    data={}
    for t in TICKERS:
        d=yf.Ticker(t).history(period='2y',auto_adjust=False)
        d.index=d.index.tz_localize(None).normalize()
        data[t]=d.sort_index()
    end=pd.Timestamp.now(tz='America/Sao_Paulo').tz_localize(None).normalize()-pd.Timedelta(days=1)
    sessions=xc.get_calendar('BVMF').sessions_in_range(end-pd.Timedelta(days=90),end).tz_localize(None)
    print(json.dumps(backtest(data,sessions),indent=2))
