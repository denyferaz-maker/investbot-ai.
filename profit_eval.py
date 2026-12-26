"""InvestBot 7.9 — pesquisa exclusivamente virtual.
Não altera paper_state.json, estratégia operacional, risco ou Telegram.
"""
import json
import math
from dataclasses import dataclass, asdict
from pathlib import Path
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from paper_bot import step, features, validate_sessions, recover_quotes, TICKERS
from paper_report import metrics

CAPITAL = 1000.0
UNIVERSE = tuple(TICKERS) + ('BBAS3.SA','BBDC4.SA','WEGE3.SA','ABEV3.SA')

@dataclass(frozen=True)
class Config:
    mode: str = 'momentum'
    horizon: int = 20
    volume: float = 1.0
    market_filter: bool = False
    stop: float = .03
    target: float = .06
    ml_floor: float = .55

BASE = Config()
CONFIGS = tuple(dict.fromkeys(
    [BASE] + [
        Config(mode,horizon,volume,gate,stop,target)
        for mode in ('momentum','strength')
        for horizon in (20,60)
        for volume,gate in ((1.,False),(.8,True))
        for stop,target in ((.03,.06),(.02,.05))
    ] + [
        Config('ml',20,volume,gate,stop,target,floor)
        for volume,gate in ((1.,False),(.8,True))
        for stop,target in ((.03,.06),(.02,.05))
        for floor in (.52,.58)
    ]
))

def indicators(d):
    x = features(d)
    x['mom60'] = d.Close.pct_change(60)
    return x

def ml_scores(d, days):
    """Monthly expanding/recent training, with an embargo for open-to-open labels."""
    x = features(d)
    future = d.Open.shift(-6) / d.Open.shift(-1) - 1
    labels = (future > .002).astype(int)
    pred = {}
    model = None
    fitted_month = None
    for day in days:
        i = d.index.get_loc(day)
        month = (day.year, day.month)
        if month != fitted_month:
            fitted_month = month
            model = None
            # The final training target uses open at observation i at latest.
            stop = max(0,i-5)
            train = x.iloc[max(0,stop-504):stop].copy()
            train['y'] = labels.iloc[max(0,stop-504):stop]
            train = train.loc[future.notna()].dropna()
            if len(train) >= 100 and train.y.nunique() == 2:
                model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=300, random_state=42))
                model.fit(train[x.columns], train.y)
        z = x.loc[[day]]
        pred[day] = float(model.predict_proba(z)[0,1]) if model is not None and not z.isna().any().any() else None
    return pred

def prepare(data, days):
    validate_sessions(data, days)
    ix = {t:indicators(d) for t,d in data.items()}
    ai = {t:ml_scores(d,days) for t,d in data.items()}
    # All price access by the execution engine is restricted to the current day.
    daily = {day:{t:d.loc[day:day] for t,d in data.items()} for day in days}
    return ix,ai,daily

def rank(day, ix, ai, config):
    market = ix['BOVA11.SA'].loc[day]
    risk_off = config.market_filter and (
        pd.isna(market.trend) or pd.isna(market.vol)
        or market.trend < -.01 or market.vol > .04)
    rows=[]
    for t, df in ix.items():
        z=df.loc[day]
        mom=z.mom if config.horizon==20 else z.mom60
        good=all(math.isfinite(float(v)) for v in (mom,z.vol,z.volume,z.trend))
        score=None
        eligible=False
        if good:
            if config.mode=='ml':
                score=ai[t].get(day)
                eligible=score is not None and score>=config.ml_floor and mom>0 and z.trend>0
            elif config.mode=='strength':
                raw=mom/max(float(z.vol),.005)
                score=float(.5+math.atan(raw)/math.pi)
                eligible=mom>0 and z.trend>0
            else:
                score=float(max(0,min(1,.5+mom)))
                eligible=mom>0
            eligible=bool(eligible and not risk_off and z.volume>=config.volume and z.vol<=.04)
        rows.append(dict(ticker=t,score=score,eligible=eligible,reason='Pesquisa 7.9'))
    return rows

def simulate(prepared, days, config, rates=None):
    if config not in CONFIGS:
        raise ValueError('Configuracao fora da grade de pesquisa')
    ix,ai,daily=prepared
    s=dict(initial_capital=CAPITAL,cash=CAPITAL,peak=CAPITAL,position=None,pending=None,history=[],orders=[],halt=False)
    accrued=0.
    for i,day in enumerate(days):
        if rates is not None and i:
            value=float(rates.loc[day])
            if not math.isfinite(value) or value<0: raise ValueError('CDI invalido')
            amount=s['cash']*value/100
            s['cash']+=amount
            accrued+=amount
        step(s,daily[day],day,ranker=lambda _:rank(day,ix,ai,config))
        p=s['position']
        # The existing engine's protective exits take precedence. Never loosen stop or target.
        if p and not s['pending']:
            close=float(daily[day][p['ticker']].loc[day,'Close'])
            if close<=p['entry']*(1-config.stop) or close>=p['entry']*(1+config.target):
                s['pending']=dict(side='SELL',ticker=p['ticker'],reason='Saida de pesquisa')
                s['history'][-1]['signal']=s['pending']
    m=metrics(s)
    notional=sum(o['qty']*o['price'] for o in s['orders'])
    exposure=max((p['equity']-p['cash'] for p in s['history']),default=0)
    m.update(interest=accrued,fees=notional*.001,halt=bool(s['halt']),
             max_marked_exposure=exposure,orders=len(s['orders']),
             stress_return_pct=m['return_pct']-100*notional*.001/CAPITAL)
    return m

def select(development):
    """Choose only on development; require consistency under incremental costs."""
    qualifying=[r for r in development if all(
        w['drawdown']<=5 and not w['halt'] and w['closed']>=5 and w['stress_return_pct']>0
        for w in r['windows'])]
    if not qualifying: return None
    return max(qualifying,key=lambda r:(sum(w['stress_return_pct'] for w in r['windows']),
                                      min(w['stress_return_pct'] for w in r['windows'])))

def benchmark(data, days, rates):
    d=data['BOVA11.SA'].Close
    a,b=float(d.loc[days[0]]),float(d.loc[days[-1]])
    result=dict(bova11_price_pct=100*(b/a-1),cash_pct=0.,cdi_gross_pct=None)
    if rates is not None:
        aligned=rates.reindex(days[1:])
        if not aligned.isna().any() and aligned.map(lambda x:math.isfinite(x) and x>=0).all():
            result['cdi_gross_pct']=100*((1+aligned/100).prod()-1)
    return result

def compare(data, days, rates, end):
    if len(days)<700: raise ValueError('Historico de pesquisa insuficiente')
    end=pd.Timestamp(end)
    cut=end-pd.DateOffset(months=12)
    mid=end-pd.DateOffset(months=36)
    dev1=days[days<=mid]
    dev2=days[(days>mid)&(days<=cut)]
    test=days[days>cut]
    if min(map(len,(dev1,dev2,test)))<150: raise ValueError('Janelas insuficientes')
    if not (dev1[-1]<dev2[0] and dev2[-1]<test[0]): raise ValueError('Janelas sobrepostas')
    prepared=prepare(data,days)
    development=[]
    for config in CONFIGS:
        development.append(dict(config=asdict(config),windows=[simulate(prepared,w,config) for w in (dev1,dev2)]))
    winner=select(development)
    selected=Config(**winner['config']) if winner else None
    bench=benchmark(data,test,rates)
    def assess(c):
        plain=simulate(prepared,test,c)
        gross=simulate(prepared,test,c,rates) if bench['cdi_gross_pct'] is not None else None
        return dict(config=asdict(c),trading_only=plain,with_hypothetical_gross_cdi=gross)
    result=dict(capital=CAPITAL,universe=list(data),development_dates=[[str(w[0].date()),str(w[-1].date())] for w in (dev1,dev2)],
                holdout_dates=[str(test[0].date()),str(test[-1].date())],development=development,
                selected=asdict(selected) if selected else None,holdout=assess(selected) if selected else None,
                momentum_reference=assess(BASE),benchmarks=bench,
                automatic_deployment=False,real_orders=False,previously_seen_history=True,
                limitations=['Retrospective; final window not used to pick the winner but overlaps earlier project research.',
                             'Daily close signals, next open execution; gaps may exceed risk limits.',
                             'Price-only data; proventos, impostos and corporate actions not modeled.',
                             'Stress subtracts an extra 0.1% of order notional, not a separate execution path.',
                             'CDI gross hypothetical accrual; not a guaranteed product return.'])
    return result

def continuous_data(data, required, days):
    """Evaluation sessions are mandatory. Only an incomplete *warm-up* may be shortened."""
    validate_sessions(data, days)
    warm_days=required[required<days[0]]
    bad=set()
    for t,d in data.items():
        for day in warm_days:
            try:
                validate_sessions({t:d},[day])
            except (RuntimeError,ValueError,TypeError,KeyError):
                bad.add(day)
    keep=required[required>max(bad)] if bad else required
    if len(keep[keep<days[0]])<180:
        raise ValueError('Aquecimento continuo insuficiente; nao simular com lacunas')
    validate_sessions(data,keep)
    return {t:d.loc[keep] for t,d in data.items()}, keep, sorted(bad)

def run(end):
    import exchange_calendars as xc
    import yfinance as yf
    end=pd.Timestamp(end).normalize()
    if end>=pd.Timestamp.now(tz='America/Sao_Paulo').tz_localize(None).normalize():
        raise ValueError('Apenas sessoes encerradas')
    cal=xc.get_calendar('BVMF')
    start=end-pd.DateOffset(years=5)
    warm=start-pd.DateOffset(years=2)
    days=cal.sessions_in_range(start,end).tz_localize(None)
    required=cal.sessions_in_range(warm,end).tz_localize(None)
    data={}
    for t in UNIVERSE:
        d=yf.Ticker(t).history(start=str(warm.date()),end=str((end+pd.Timedelta(days=1)).date()),auto_adjust=False)
        if d.empty: raise RuntimeError('Sem cotacao: '+t)
        d.index=d.index.tz_localize(None).normalize()
        d=d.loc[~d.index.duplicated(keep='last')].sort_index()
        data[t]=recover_quotes(t,d,required)
    data,used,warm_gaps=continuous_data(data,required,days)
    if warm_gaps:
        print('Aquecimento encurtado por lacunas (fora da avaliacao):', [str(x.date()) for x in warm_gaps])
    rates=None
    url='https://api.bcb.gov.br/dados/serie/bcdata.sgs.12/dados?formato=json&dataInicial='+start.strftime('%d/%m/%Y')+'&dataFinal='+end.strftime('%d/%m/%Y')
    try:
        raw=pd.read_json(url)
        rates=pd.Series(pd.to_numeric(raw.valor).values,index=pd.to_datetime(raw.data,format='%d/%m/%Y'))
        if rates.index.has_duplicates: rates=None
    except Exception:
        print('CDI indisponivel; relatorio sem rendimento hipotetico.')
    result=compare(data,days,rates,end)
    result['warmup_start']=str(used[0].date())
    result['warmup_gaps']=[str(x.date()) for x in warm_gaps]
    return result

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument('--end',required=True)
    output=json.dumps(run(p.parse_args().end),indent=2,allow_nan=False)
    Path('profit_results.json').write_text(output)
    print(output)
