import json, pathlib, datetime as dt
import pandas as pd
import yfinance as yf
from sklearn.ensemble import RandomForestClassifier
P=pathlib.Path('paper_state.json')
TICKERS=['ITUB4.SA','PETR4.SA','VALE3.SA','BOVA11.SA','IVVB11.SA']
def features(d):
 c=d.Close; r=c.pct_change()
 return pd.DataFrame({'mom':c.pct_change(20),'trend':c.rolling(20).mean()/c.rolling(60).mean()-1,'vol':r.rolling(20).std(),'volume':d.Volume/d.Volume.rolling(20).median(),'short':c.pct_change(5)}).replace([float('inf'),-float('inf')],float('nan'))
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
 if common.empty: raise RuntimeError('Sem pregao comum')
 now=pd.Timestamp.now(tz='America/Sao_Paulo')
 cutoff=pd.Timestamp(now.date())
 if now.hour<19: cutoff-=pd.Timedelta(days=1)
 common=common[common<=cutoff]
 if common.empty: raise RuntimeError('Sem pregao encerrado comum')
 day=common.max()
 data={t:d.loc[:day].copy() for t,d in data.items()}
 print('Pregao comum selecionado:',day)
 if (pd.Timestamp.now(tz='America/Sao_Paulo').date()-day.date()).days>4: raise RuntimeError('Dados antigos')
 days=common[common>pd.Timestamp(s['history'][-1]['date'])] if s['history'] else common[-1:]
 if s['history'] and pd.Timestamp(s['history'][-1]['date']) not in common: raise RuntimeError('Histórico fora da cobertura')
 if s['history']:
  prev=pd.Timestamp(s['history'][-1]['date'])
  if any(not d.loc[(d.index>prev)&(d.index<=day)].index.equals(days) for d in data.values()): raise RuntimeError('Cotações divergentes entre ativos')
 for session in days:
  step(s,{t:d.loc[:session].copy() for t,d in data.items()},session)
  print(json.dumps(s['history'][-1]))
 if len(days):
  tmp=P.with_suffix('.tmp')
  tmp.write_text(json.dumps(s,indent=2,allow_nan=False))
  tmp.replace(P)
def step(s,data,day):
 date=str(day.date())
 p=s['position']; order=s['pending']; s['pending']=None
 if order:
  t=order['ticker']; price=float(data[t].loc[day,'Open'])
  if order['side']=='SELL' and p and p['ticker']==t:
   s['cash']+=p['qty']*price*.999
   s['orders'].append({'date':date,'side':'SELL','ticker':t,'qty':p['qty'],'price':price}); p=None
  elif order['side']=='BUY' and not p and not s['halt']:
   q=int(min(250/(price*1.001),s['cash']/(price*1.001),2.5/(price*.03)))
   if q>0:
    s['cash']-=q*price*1.001; p={'ticker':t,'qty':q,'entry':price}
    s['orders'].append({'date':date,'side':'BUY','ticker':t,'qty':q,'price':price})
 s['position']=p
 equity=s['cash']+(p['qty']*float(data[p['ticker']].loc[day,'Close']) if p else 0)
 s['peak']=max(s['peak'],equity); s['halt']=s['halt'] or equity<=s['peak']*.95
 if p:
  price=float(data[p['ticker']].loc[day,'Close'])
  if s['halt'] or price<=p['entry']*.97 or price>=p['entry']*1.06: s['pending']={'side':'SELL','ticker':p['ticker']}
 elif not s['halt']:
  candidates=[]
  for t,d in data.items():
   x=features(d); future=d.Open.shift(-6)/d.Open.shift(-1)-1
   train=x.assign(y=(future>.002).astype(int)).loc[future.notna()].dropna()
   if len(train)<100 or train.y.nunique()<2 or x.iloc[-1].isna().any(): continue
   model=RandomForestClassifier(n_estimators=100,max_depth=4,min_samples_leaf=25,random_state=42,n_jobs=1)
   model.fit(train[x.columns],train.y); prob=float(model.predict_proba(x.iloc[[-1]])[0,1]); z=x.iloc[-1]
   if prob>=.55 and z.trend>0 and z.mom>0 and z.volume>=1 and z.vol<=.04: candidates.append((prob,t))
  if candidates: s['pending']={'side':'BUY','ticker':max(candidates)[1]}
 s['history'].append({'date':date,'equity':round(equity,2),'cash':round(s['cash'],2),'signal':s['pending'],'halt':s['halt']})
if __name__=='__main__': run()
