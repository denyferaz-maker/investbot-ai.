import json, pathlib, datetime as dt, math
import pandas as pd
import yfinance as yf
from sklearn.ensemble import RandomForestClassifier
P=pathlib.Path('paper_state.json')
TICKERS=['ITUB4.SA','PETR4.SA','VALE3.SA','BOVA11.SA','IVVB11.SA']
def features(d):
 c=d.Close; r=c.pct_change()
 return pd.DataFrame({'mom':c.pct_change(20),'trend':c.rolling(20).mean()/c.rolling(60).mean()-1,'vol':r.rolling(20).std(),'volume':d.Volume/d.Volume.rolling(20).median(),'short':c.pct_change(5)}).replace([float('inf'),-float('inf')],float('nan'))
def validate_sessions(data, expected):
 missing=[]
 for t,d in data.items():
  for day in expected:
   if day not in d.index:
    missing.append(f'{t}: {day.date()} ausente')
   elif any(not math.isfinite(float(d.loc[day,k])) or float(d.loc[day,k])<=0 for k in ('Open','Close')):
    missing.append(f'{t}: {day.date()} preco invalido')
 if missing: raise RuntimeError('Cotacoes incompletas: '+'; '.join(missing))

def recover_quotes(t,d,expected,fetch=None):
 # Retry the same provider with an explicit date range; never synthesize prices.
 if fetch is None:
  fetch=lambda **kw: yf.Ticker(t).history(**kw)
 for attempt in range(3):
  try:
   validate_sessions({t:d},expected)
   return d
  except RuntimeError:
   pass
  try:
   fresh=fetch(start=str((expected[0]-pd.Timedelta(days=[0,7,30][attempt])).date()),end=str((expected[-1]+pd.Timedelta(days=[1,3,7][attempt])).date()),interval='1d',auto_adjust=False,repair=True,timeout=15)
   if fresh.empty: continue
   fresh.index=fresh.index.tz_localize(None).normalize()
   fresh=fresh.loc[~fresh.index.duplicated(keep='last')]
   for day in expected:
    if day not in fresh.index: continue
    try: validate_sessions({t:fresh},[day])
    except RuntimeError: continue
    if day in d.index:
     try:
      validate_sessions({t:d},[day])
      continue
     except RuntimeError: pass
    d=pd.concat([d.drop(index=day,errors='ignore'),fresh.loc[[day]]]).sort_index()
    print(t,'cotacao recuperada:',day.date())
  except Exception as exc:
   print(t,'tentativa de recuperacao:',type(exc).__name__)
 return d

CACHE=pathlib.Path('quote_cache.json')
def load_cache():
 if not CACHE.exists(): return {}
 return json.loads(CACHE.read_text())

def merge_cached(t,d,expected,cache):
 for day in expected:
  try:
   validate_sessions({t:d},[day])
   continue
  except RuntimeError: pass
  row=cache.get(t,{}).get(str(day.date()))
  if not row: continue
  fresh=pd.DataFrame([row],index=pd.DatetimeIndex([day]))
  try: validate_sessions({t:fresh},[day])
  except (RuntimeError,ValueError,TypeError,KeyError): continue
  d=pd.concat([d.drop(index=day,errors='ignore'),fresh]).sort_index()
  print(t,'cotacao em cache:',day.date())
 return d

def save_cache(data,expected,cache):
 for t,d in data.items():
  rows=cache.setdefault(t,{})
  for day in expected:
   validate_sessions({t:d},[day])
   row=d.loc[day]
   rows[str(day.date())]={k:float(row[k]) for k in ('Open','High','Low','Close','Volume') if k in row and pd.notna(row[k]) and math.isfinite(float(row[k]))}
 tmp=CACHE.with_suffix('.tmp')
 tmp.write_text(json.dumps(cache,allow_nan=False))
 tmp.replace(CACHE)

def run():
 s=json.loads(P.read_text()) if P.exists() else {'cash':500.,'position':None,'pending':None,'history':[],'orders':[],'peak':500.,'halt':False}
 data={}
 for t in TICKERS:
  d=yf.Ticker(t).history(period='2y',auto_adjust=False)
  if d.empty: raise RuntimeError('Sem cotação: '+t)
  d.index=d.index.tz_localize(None).normalize()
  data[t]=d
 # Use only a shared completed session; never mix dates or use future rows.
 common=None
 for t,d in data.items():
  d=d.sort_index(); d=d.loc[~d.index.duplicated(keep='last')]
  data[t]=d
  print(t, 'ultima cotacao:', d.index[-1])
  common=d.index if common is None else common.intersection(d.index)

 now=pd.Timestamp.now(tz='America/Sao_Paulo')
 cutoff=pd.Timestamp(now.date())
 if now.hour<19: cutoff-=pd.Timedelta(days=1)
 import exchange_calendars as xc
 cal=xc.get_calendar('BVMF')
 start=pd.Timestamp(s['history'][-1]['date']) if s['history'] else cutoff-pd.Timedelta(days=10)
 expected=cal.sessions_in_range(start,cutoff).tz_localize(None)
 if len(expected)==0: raise RuntimeError('Sem sessoes previstas')
 required=expected if s['history'] else expected[-1:]
 cache=load_cache()
 data={t:recover_quotes(t,merge_cached(t,d,required,cache),required) for t,d in data.items()}
 try: validate_sessions(data,required)
 except RuntimeError as exc:
  pathlib.Path('quote_error.txt').write_text(str(exc))
  raise
 save_cache(data,required,cache)
 common=expected
 for d in data.values(): common=common.intersection(d.index)
 common=common[common<=cutoff]
 if common.empty: raise RuntimeError('Sem pregao encerrado comum')
 day=common.max()
 data={t:d.loc[:day].copy() for t,d in data.items()}
 print('Pregao comum selecionado:',day)

 days=common[common>pd.Timestamp(s['history'][-1]['date'])] if s['history'] else common[-1:]
 if s['history'] and pd.Timestamp(s['history'][-1]['date']) not in common: raise RuntimeError('Histórico fora da cobertura')
 if s['history']:
  prev=pd.Timestamp(s['history'][-1]['date'])
  if any(not d.loc[(d.index>prev)&(d.index<=day)].index.equals(days) for d in data.values()): raise RuntimeError('Cotações divergentes entre ativos')
 # Benchmark uses the same completed sessions and starts at the first recorded close.
 try: benchmark=yf.Ticker('^BVSP').history(period='2y',auto_adjust=False)
 except Exception: benchmark=pd.DataFrame()
 if not benchmark.empty:
  benchmark.index=benchmark.index.tz_localize(None).normalize()
  benchmark=benchmark.loc[~benchmark.index.duplicated(keep='last'),'Close']
 else: benchmark=pd.Series(dtype=float)
 for session in days:
  step(s,{t:d.loc[:session].copy() for t,d in data.items()},session)
  print(json.dumps(s['history'][-1]))
 from capital_migration import migrate
 changed=bool(len(days))
 changed=migrate(s) or changed
 for row in s['history']:
  value=benchmark.get(pd.Timestamp(row['date']))
  if value is not None and math.isfinite(float(value)) and float(value)>0 and row.get('ibov_close')!=float(value):
   row['ibov_close']=float(value); changed=True
 if changed:
  tmp=P.with_suffix('.tmp')
  tmp.write_text(json.dumps(s,indent=2,allow_nan=False))
  tmp.replace(P)
def rank_assets(data):
 rows=[]
 for t,d in data.items():
  x=features(d); future=d.Open.shift(-6)/d.Open.shift(-1)-1
  train=x.assign(y=(future>.002).astype(int)).loc[future.notna()].dropna()
  if len(train)<100 or train.y.nunique()<2 or x.iloc[-1].isna().any():
   rows.append({'ticker':t,'score':None,'eligible':False,'reason':'Dados insuficientes'})
   continue
  model=RandomForestClassifier(n_estimators=100,max_depth=4,min_samples_leaf=25,random_state=42,n_jobs=1)
  model.fit(train[x.columns],train.y)
  score=float(model.predict_proba(x.iloc[[-1]])[0,1]); z=x.iloc[-1]
  checks={'score abaixo de 55%':score>=.55,'tendencia nao positiva':z.trend>0,'momentum nao positivo':z.mom>0,'volume insuficiente':z.volume>=1,'volatilidade elevada':z.vol<=.04}
  failures=[k for k,v in checks.items() if not v]
  rows.append({'ticker':t,'score':score,'eligible':not failures,'reason':'; '.join(failures) if failures else 'Filtros aprovados'})
 return sorted(rows,key=lambda r:(r['score'] is not None,r['score'] or 0,r['ticker']),reverse=True)

def step(s,data,day,ranker=None):
 capital=float(s.get('initial_capital',500.))
 date=str(day.date())
 p=s['position']; order=s['pending']; s['pending']=None
 if order:
  t=order['ticker']; price=float(data[t].loc[day,'Open'])
  if order['side']=='SELL' and p and p['ticker']==t:
   s['cash']+=p['qty']*price*.999
   s['orders'].append({'date':date,'side':'SELL','ticker':t,'qty':p['qty'],'price':price,'reason':order.get('reason','Sinal anterior')}); p=None
  elif order['side']=='BUY' and not p and not s['halt']:
   q=int(min((capital*.5)/(price*1.001),s['cash']/(price*1.001),(capital*.005)/(price*.03)))
   if q>0:
    s['cash']-=q*price*1.001; p={'ticker':t,'qty':q,'entry':price}
    s['orders'].append({'date':date,'side':'BUY','ticker':t,'qty':q,'price':price,'reason':order.get('reason','Sinal anterior')})
 s['position']=p
 equity=s['cash']+(p['qty']*float(data[p['ticker']].loc[day,'Close']) if p else 0)
 s['peak']=max(s['peak'],equity); s['halt']=s['halt'] or equity<=s['peak']*.95
 from capital_migration import adjusted_previous
 daily_loss=bool(s['history'] and equity<=adjusted_previous(s)*.99)
 ranking=[]
 reason='Sem sinal elegivel'
 if p:
  price=float(data[p['ticker']].loc[day,'Close'])
  reason='Manter posicao'
  if s['halt']: reason='Bloqueio patrimonial'
  elif daily_loss: reason='Limite diario de perda de 1% no fechamento'
  elif price<=p['entry']*.97: reason='Stop loss no fechamento'
  elif price>=p['entry']*1.06: reason='Take profit no fechamento'
  if reason!='Manter posicao': s['pending']={'side':'SELL','ticker':p['ticker'],'reason':reason}
 elif not s['halt'] and not daily_loss:
  ranking=(ranker or rank_assets)(data)
  candidates=[(r['score'],r['ticker']) for r in ranking if r['eligible']]
  if candidates:
   prob,t=max(candidates)
   reason=f'Score {prob:.1%}; filtros da estrategia aprovados'
   s['pending']={'side':'BUY','ticker':t,'reason':reason}
 else: reason='Bloqueio patrimonial' if s['halt'] else 'Limite diario de perda de 1%'
 s['history'].append({'date':date,'equity':round(equity,2),'cash':round(s['cash'],2),'signal':s['pending'],'halt':s['halt'],'reason':reason,'daily_loss':daily_loss,'ranking':ranking})
if __name__=='__main__': run()
