"""Relatorio da carteira virtual; nenhuma ordem real."""
import json
from pathlib import Path

def metrics(s):
    capital=float(s.get('initial_capital',500.))
    h=s.get('history', [])
    equity=float(h[-1]['equity']) if h else capital
    event=s.get('capital_migration_v76',{})
    amount=float(event.get('amount',0))
    if amount and h and h[-1]['date']==event['after_date']: equity+=amount
    buys={}
    results=[]
    for o in s.get('orders', []):
        t=o['ticker']
        if o['side']=='BUY':
            buys[t]=o
        elif o['side']=='SELL' and t in buys:
            b=buys.pop(t)
            if b['qty']==o['qty']:
                results.append(o['qty']*(o['price']*.999-b['price']*1.001))
    peak=capital-amount
    dd=0.
    applied=False
    for row in h:
        if amount and not applied and row['date']>event['after_date']:
            peak+=amount
            applied=True
        peak=max(peak,row['equity'])
        dd=max(dd,1-row['equity']/peak)
    return dict(equity=equity, cash=s['cash'], profit=equity-capital,
                return_pct=(equity/capital-1)*100, drawdown=dd*100,
                wins=sum(x>0 for x in results), losses=sum(x<0 for x in results),
                closed=len(results), realized=sum(results))

def benchmark(s):
    h=s.get('history', [])
    if not h or not h[0].get('ibov_close') or not h[-1].get('ibov_close'):
        return None
    return 100*(h[-1]['ibov_close']/h[0]['ibov_close']-1)

def br(value):
    return f'{value:,.2f}'.replace(',', '_').replace('.', ',').replace('_', '.')

def report(s):
    capital=float(s.get('initial_capital',500.))
    m=metrics(s)
    h=s.get('history', [])
    p=s.get('position')
    signal=s.get('pending')
    rate=f"{100*m['wins']/m['closed']:.1f}%" if m['closed'] else 'N/D'
    lines=[
        'InvestBot 7.6 Denise | SIMULAÇÃO VIRTUAL',
        'Pregão: '+(h[-1]['date'] if h else 'sem historico'),
        'Capital aportado: R$ '+br(capital),
        f"Patrimônio: R$ {m['equity']:.2f}",
        f"Caixa: R$ {m['cash']:.2f}",
        f"Resultado total: R$ {m['profit']:+.2f} ({m['return_pct']:+.2f}%)",
        f"Resultado realizado: R$ {m['realized']:+.2f}",
        f"Operações encerradas: {m['closed']} | ganhos: {m['wins']} | perdas: {m['losses']}",
        'Taxa de acerto: '+rate,
        f"Queda maxima: {m['drawdown']:.2f}%",
        'Posição: '+(f"{p['ticker']} x {p['qty']}" if p else 'nenhuma'),
        'Próximo sinal: '+(f"{signal['side']} {signal['ticker']}" if signal else 'nenhum'),
        'Bloqueio de risco: '+('ATIVO' if s.get('halt') else 'inativo'),
        'Nenhuma operação real autorizada.'
    ]
    ibov=benchmark(s)
    lines.append('Ibovespa: '+(f'{ibov:+.2f}% desde primeiro fechamento' if ibov is not None else 'N/D'))
    if ibov is not None and h[0]['equity'] and not s.get('capital_migration_v76'):
        relative=100*(m['equity']/h[0]['equity']-1)-ibov
        lines.append(f'Diferenca vs Ibovespa: {relative:+.2f} p.p.')
    if h:
        lines.append('Motivo: '+h[-1].get('reason','Nao registrado na versao anterior'))
    if h and h[-1].get('ranking'):
        lines.append('Ranking (score RF, nao probabilidade validada):')
        for r in h[-1]['ranking']:
            score = 'N/D' if r['score'] is None else f"{r['score']:.1%}"
            lines.append(f"{r['ticker']}: {score} | {r['reason']}")
    for o in s.get('orders', [])[-5:]:
        lines.append(f"{o['date']} {o['side']} {o['ticker']} x {o['qty']} @ R$ {o['price']:.2f}")
    if h and h[-1].get('daily_loss'): lines.append('ALERTA: limite diário atingido no fechamento; saída na próxima abertura, se houver posição.')
    import re
    return '\n'.join(re.sub(r'(?<=\u005c$ )([+-]?\u005cd+\u005c.\u005cd{2})', lambda m: ('+' if m[1].startswith('+') else '')+br(float(m[1])), line) for line in lines)

if __name__=='__main__':
    print(report(json.loads(Path('paper_state.json').read_text())))
