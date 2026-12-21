import unittest
from unittest.mock import patch
import pandas as pd
from strategy_eval import compare, evaluate

class StrategyTests(unittest.TestCase):
    def test_capital_and_no_future(self):
        days=pd.date_range('2025-01-01',periods=3)
        data={'X':pd.DataFrame({'Open':[10.]*3,'Close':[10.]*3},index=days)}
        def fake(s,d,day,ranker=None):
            self.assertEqual(s['cash'],1000.)
            self.assertEqual(d['X'].index.max(),day)
            s['history'].append({'equity':1000.})
        with patch('strategy_eval.step',side_effect=fake):
            self.assertEqual(evaluate(data,days,'rf')['profit'],0.)
    def test_selection_before_holdout(self):
        days=pd.date_range('2025-01-01',periods=240)
        calls=[]
        def fake(data,period,name):
            calls.append((period[0],name))
            return {'score':1 if name=='trend' else 0}
        with patch('strategy_eval.evaluate',side_effect=fake):
            r=compare({},days)
        self.assertEqual(r['selected'],'trend')
        self.assertEqual(len(calls),9)
        self.assertFalse(r['automatic_deployment'])
