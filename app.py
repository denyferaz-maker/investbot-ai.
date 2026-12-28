import streamlit as st
import pandas as pd
import json, pathlib, requests
st.set_page_config(page_title='InvestBot 7.1',layout='centered')
st.title('InvestBot 7.1 | Simulação')
st.info('Histórico de testes: capital inicial de R$ 500. A carteira diária tem capital e indicadores próprios, abaixo. Nenhuma ordem real.')
f=st.file_uploader('Resultados JSON completos (opcional)',type='json')
p=pathlib.Path(__file__).with_name('InvestBot_5_resultados.json')
r=json.load(f if f else p.open())
n=st.selectbox('Estratégia',list(r)); k=st.selectbox('Período',list(r[n]), index=list(r[n]).index('Completo') if 'Completo' in r[n] else 0); v=r[n][k]
st.metric('Patrimônio virtual',f"R$ {v['final']:.2f}")
st.metric('Rentabilidade',f"{(v['final']/500-1)*100:.2f}%")
st.metric('Queda máxima',f"{v['dd']:.2f}%")
st.write('Bloqueio de risco:',v['halt'])
if 'curve' in v:
 c=pd.DataFrame(v['curve'],columns=['Data','Patrimônio']); c['Data']=pd.to_datetime(c.Data,format='%Y%m%d'); st.line_chart(c.set_index('Data'))
 a,b=c.Data.min(),c.Data.max()
 st.dataframe(pd.DataFrame(v['trades'],columns=['Data','Ativo','Operação','Quantidade','Preço','Resultado']))
else:
 a,b=pd.to_datetime(v['start']),pd.to_datetime(v['end'])
 st.write('Ordens simuladas:',v['orders'])
 st.caption('Resumo histórico. Importe o JSON original para visualizar a curva diária e todas as ordens.')
st.subheader('Comparação de preservação de capital')
st.caption('Combinação contábil de dois resultados independentes, não um backtest com orçamento reduzido.')
w=st.slider('Parcela teórica em CDI (%)',0,100,80)/100
if st.button('Consultar CDI oficial e comparar'):
 try:
  u='https://api.bcb.gov.br/dados/serie/bcdata.sgs.12/dados'
  resp=requests.get(u,params={'formato':'json','dataInicial':a.strftime('%d/%m/%Y'),'dataFinal':b.strftime('%d/%m/%Y')},timeout=20); resp.raise_for_status()
  d=pd.DataFrame(resp.json()); d['data']=pd.to_datetime(d.data,dayfirst=True); d=d.sort_values('data')
  if d.empty or (d.data.min()-a).days>4 or (b-d.data.max()).days>4: raise ValueError('Cobertura insuficiente')
  if d.data.duplicated().any(): raise ValueError('Datas duplicadas')
  rates=pd.to_numeric(d.valor,errors='raise')/100
  if not rates.between(0,0.01).all(): raise ValueError('Taxas fora da faixa esperada')
  if 'curve' in v and not set(c.Data).issubset(set(d.data)): raise ValueError('Faltam taxas em pregões do histórico')
  cdi=500*(1+rates).prod()
  mix=w*cdi+(1-w)*v['final']
  st.metric('CDI bruto',f'R$ {cdi:.2f}')
  st.metric('Combinação teórica',f'R$ {mix:.2f}',f'{(mix/500-1)*100:.2f}%')
  st.metric('Diferença frente ao CDI',f'R$ {mix-cdi:.2f}')
  st.bar_chart(pd.DataFrame({'Patrimônio':[v['final'],mix,cdi]},index=['Estratégia','Combinação','CDI']))
  st.caption(f'{len(d)} taxas recebidas. Sem impostos, sem rebalanceamento e sem simulação de lotes inteiros para a parcela de Bolsa.')
 except Exception as e: st.warning(f'CDI indisponível ou incompleto: {e}')
st.caption('Resultados históricos não garantem retorno futuro. Cotações não ajustadas por eventos corporativos; sem impostos.')

st.divider()
st.subheader('Carteira virtual diária — experimental')
state=pathlib.Path(__file__).with_name('paper_state.json')
if state.exists():
 s=json.loads(state.read_text())
 h=pd.DataFrame(s['history'])
 from dashboard_metrics import dashboard_metrics, cdi_balance
 dm=dashboard_metrics(s)
 if not h.empty:
  st.metric('Patrimônio da simulação diária',f"R$ {dm['equity']:.2f}")
  st.metric('Capital virtual aportado',f"R$ {dm['capital']:.2f}")
  st.metric('Resultado virtual (sem aporte)',f"R$ {dm['profit']:+.2f}")
  if dm['contribution']:
   st.caption(f"Aporte virtual de R$ {dm['contribution']:.2f} após o fechamento de {dm['after_date']}. Não é lucro.")
  st.caption('Último pregão processado: '+str(h.iloc[-1].date))
  st.caption('Patrimônio por fechamento, incluindo aportes; este gráfico não é rentabilidade.')
  st.line_chart(h.set_index('date').equity)
  st.dataframe(h)
 st.write('Posição:',s['position'])
 st.write('Sinal para próximo pregão:',s['pending'])
 st.dataframe(pd.DataFrame(s['orders']))
else:
 st.info('Aguardando primeira execução bem-sucedida. Capital inicial virtual R$ 500.')
st.caption('Fonte experimental Yahoo Finance, não oficial B3. Sem garantia de disponibilidade ou execução. Nenhuma ordem real.')

if state.exists() and not h.empty:
 st.metric('Saldo disponível',f"R$ {s['cash']:.2f}")
 st.metric('Retorno da carteira diária (sem aportes)', f"{dm['return_pct']:+.2f}%" if dm['return_pct'] is not None else 'N/D')
 st.write('Bloqueio de risco:', 'Ativo' if s['halt'] else 'Inativo')
 st.download_button('Baixar relatório diário',h.to_csv(index=False),'investbot_diario.csv','text/csv')
 if st.button('Comparar carteira diária com CDI'):
  try:
   a=pd.Timestamp(h.iloc[0].date); b=pd.Timestamp(h.iloc[-1].date)
   resp=requests.get('https://api.bcb.gov.br/dados/serie/bcdata.sgs.12/dados',params={'formato':'json','dataInicial':a.strftime('%d/%m/%Y'),'dataFinal':b.strftime('%d/%m/%Y')},timeout=20)
   resp.raise_for_status()
   d=pd.DataFrame(resp.json())
   d['data']=pd.to_datetime(d.data,dayfirst=True)
   rates=pd.to_numeric(d.valor)/100
   if d.data.duplicated().any() or not rates.between(0,.01).all() or not set(pd.to_datetime(h.date.iloc[1:])).issubset(set(d.data)): raise ValueError('Cobertura ou taxas inválidas')
   cdi=cdi_balance(s,dict(zip(d.data.dt.strftime('%Y-%m-%d'),rates)))
   st.metric('CDI bruto com os mesmos aportes',f'R$ {cdi:.2f}')
   st.metric('Diferença frente ao CDI',f"R$ {dm['equity']-cdi:.2f}")
   st.caption(f'Comparação de {a.date()} a {b.date()}, desde o primeiro fechamento, mesmos aportes, sem impostos.')
  except Exception as e: st.warning(f'CDI indisponível: {e}')

if state.exists():
 from paper_report import metrics
 m=metrics(s)
 st.subheader('Indicadores da carteira virtual')
 st.metric('Resultado realizado',f"R$ {m['realized']:.2f}")
 st.metric('Queda maxima',f"{m['drawdown']:.2f}%")
 st.metric('Operacoes encerradas',m['closed'])
 st.metric('Taxa de acerto',f"{100*m['wins']/m['closed']:.1f}%" if m['closed'] else 'N/D')
 if not h.empty:
  dates=pd.to_datetime(h.date)
  series=pd.Series(dm['index'],dtype=float)
  series.index=pd.to_datetime(series.index)
  for label, freq in [('Semanal','W-FRI'),('Mensal','M')]:
   last=series.groupby(series.index.to_period(freq)).last()
   last.index=last.index.astype(str)
   st.write(label+' — retorno sem aportes entre fechamentos disponíveis (%)')
   st.dataframe(last.pct_change(fill_method=None).mul(100).dropna())

if state.exists():
 from paper_report import benchmark
 ibov=benchmark(s)
 st.metric('Ibovespa desde primeiro fechamento',f'{ibov:+.2f}%' if ibov is not None else 'N/D')
 if not h.empty and 'ibov_close' in h and h.iloc[0].get('ibov_close',0)>0:
  st.line_chart(pd.DataFrame({'Carteira (sem aportes)':h.date.map(dm['index']),'Ibovespa':100*h.ibov_close/h.iloc[0].ibov_close,'Data':h.date}).set_index('Data'))
 st.caption('Indice de referencia via Yahoo Finance; base 100 no primeiro fechamento, sem custos de replicacao.')
