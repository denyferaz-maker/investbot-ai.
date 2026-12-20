import streamlit as st
import pandas as pd
import json, pathlib, requests
st.set_page_config(page_title='InvestBot 5.0',layout='centered')
st.title('InvestBot 5.0 | Simulação')
st.info('Capital virtual: R$ 500. Nenhuma ordem real. Painel histórico, sem atualização automática.')
f=st.file_uploader('Resultados JSON completos (opcional)',type='json')
p=pathlib.Path(__file__).with_name('InvestBot_5_resultados.json')
r=json.load(f if f else p.open())
n=st.selectbox('Estratégia',list(r)); k=st.selectbox('Período',list(r[n])); v=r[n][k]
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
if st.button('Consultar CDI oficial'):
 try:
  u='https://api.bcb.gov.br/dados/serie/bcdata.sgs.12/dados'
  resp=requests.get(u,params={'formato':'json','dataInicial':a.strftime('%d/%m/%Y'),'dataFinal':b.strftime('%d/%m/%Y')},timeout=20); resp.raise_for_status()
  d=pd.DataFrame(resp.json()); d['data']=pd.to_datetime(d.data,dayfirst=True); d=d.sort_values('data')
  if d.empty or (d.data.min()-a).days>4 or (b-d.data.max()).days>4: raise ValueError('Cobertura insuficiente')
  st.metric('CDI bruto',f"R$ {500*(1+pd.to_numeric(d.valor)/100).prod():.2f}")
 except Exception as e: st.warning(f'CDI indisponível ou incompleto: {e}')
st.caption('Resultados históricos não garantem retorno futuro. Cotações não ajustadas por eventos corporativos; sem impostos.')
