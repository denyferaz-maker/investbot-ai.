import unittest
import pandas as pd
from capital_migration import migrate,adjusted_previous
from paper_report import metrics
from hybrid_eval import baselines

class V76Tests(unittest.TestCase):
    def test_migration(self):
        s=dict(cash=490.,peak=500.,position=None,pending=None,halt=True,history=[dict(date='2026-12-18',equity=490.)],orders=[])
        old=s['history'].copy()
        self.assertTrue(migrate(s))
        self.assertFalse(migrate(s))
        self.assertEqual(s['history'],old)
        self.assertTrue(s['halt'])
        self.assertEqual(adjusted_previous(s),990.)
        self.assertEqual(metrics(s)['profit'],-10.)
        self.assertAlmostEqual(metrics(s)['drawdown'],2.)
    def test_defer(self):
        self.assertFalse(migrate(dict(position={'qty':1},history=[])))
    def test_benchmarks(self):
        days=pd.date_range('2026-12-17',periods=2)
        data={'BOVA11.SA':pd.DataFrame({'Open':[100,100],'Close':[100,110]},index=days)}
        cdi=pd.Series([.05,.05],index=days)
        self.assertAlmostEqual(baselines(data,days,cdi)['cdi_pct'],.100025)
        with self.assertRaises(ValueError): baselines(data,days,cdi.iloc[:1])
