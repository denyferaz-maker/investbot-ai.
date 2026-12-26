import unittest, math
import numpy as np
import pandas as pd
from profit_eval import BASE,CONFIGS,Config,indicators,ml_scores,rank,prepare,simulate,select,benchmark,continuous_data

class ProfitTests(unittest.TestCase):
    def setUp(self):
        self.idx=pd.bdate_range('2021-01-04',periods=340)
        v=np.arange(len(self.idx))
        close=20*np.exp(.0015*v+.012*np.sin(v/3))
        self.d=pd.DataFrame(dict(Open=close*.999,Close=close,Volume=np.full(len(v),1000000)),index=self.idx)
        self.days=self.idx[260:290]
        self.data={'BOVA11.SA': self.d.copy(), 'PETR4.SA': self.d.copy()}

    def test_risk_grid(self):
        self.assertTrue(all(.02<=c.stop<=.03 and .05<=c.target<=.06 for c in CONFIGS))

    def test_ml_no_future(self):
        short=self.d.loc[:self.days[8]]
        a=ml_scores(self.d,self.days[:9])
        b=ml_scores(short,self.days[:9])
        self.assertEqual(a.keys(),b.keys())
        for t in a:
            if a[t] is None: self.assertIsNone(b[t])
            else: self.assertAlmostEqual(a[t],b[t],places=12)

    def test_price_views_current_only_and_no_state_files(self):
        prep=prepare(self.data,self.days)
        for day, frames in prep[2].items():
            self.assertTrue(all(d.index.equals(pd.DatetimeIndex([day])) for d in frames.values()))
        result=simulate(prep,self.days,BASE)
        self.assertTrue(math.isfinite(result['return_pct']))
        self.assertLessEqual(result['stress_return_pct'],result['return_pct'])
        self.assertEqual(result['interest'],0.)

    def test_selection_rejects_unsafe(self):
        w=lambda ret,dd=1,halt=False,closed=10:dict(stress_return_pct=ret,drawdown=dd,halt=halt,closed=closed)
        unsafe=dict(config='unsafe',windows=[w(100,6),w(100)])
        inconsistent=dict(config='inconsistent',windows=[w(9),w(-1)])
        robust=dict(config='robust',windows=[w(4),w(5)])
        self.assertIs(select([unsafe,inconsistent,robust]),robust)
        self.assertIsNone(select([unsafe,inconsistent]))

    def test_benchmark_same_dates_and_cdi_missing(self):
        rates=pd.Series(.01,index=self.days)
        b=benchmark(self.data,self.days,rates)
        self.assertAlmostEqual(b['cdi_gross_pct'],100*((1+.0001)**(len(self.days)-1)-1))
        self.assertIsNone(benchmark(self.data,self.days,rates.drop(self.days[4]))['cdi_gross_pct'])
        self.assertAlmostEqual(b['bova11_price_pct'],100*(self.d.Close.loc[self.days[-1]]/self.d.Close.loc[self.days[0]]-1))

    def test_warm_gap_not_evaluation_gap(self):
        required=self.idx[:290]
        bad=self.idx[10]
        data={**self.data,'PETR4.SA':self.d.drop(bad)}
        result,used,gaps=continuous_data(data,required,self.days)
        self.assertEqual(gaps,[bad])
        self.assertEqual(used[0],self.idx[11])
        self.assertTrue(all(d.index.equals(used) for d in result.values()))
        data['PETR4.SA']=data['PETR4.SA'].drop(self.days[3])
        with self.assertRaises(RuntimeError):
            continuous_data(data,required,self.days)

    def test_market_filter(self):
        day=self.days[0]
        x={t:indicators(d) for t,d in self.data.items()}
        x['BOVA11.SA'].loc[day,'trend']=-.02
        self.assertFalse(any(row['eligible'] for row in rank(day,x,{},Config('momentum',20,.8,True,.02,.05))))

if __name__=='__main__': unittest.main()
