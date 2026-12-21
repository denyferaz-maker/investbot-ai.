import unittest
from unittest.mock import patch
import pandas as pd
from historical_eval import compare

class HistoricalTests(unittest.TestCase):
    def test_baselines_and_costs(self):
        days=pd.date_range('2026-01-01',periods=2)
        data={'BOVA11.SA':pd.DataFrame({'Open':[100.,110.],'Close':[100.,110.]},index=days)}
        fake={'metrics':{'wins':0,'closed':0,'return_pct':0.},'state':{'orders':[],'position':None}}
        with patch('historical_eval.backtest',return_value=fake):
            m=compare(data,days)['metrics']
        self.assertAlmostEqual(m['bova_buy_hold_pct'],7.92)
        self.assertEqual(m['simulated_costs'],0)
        self.assertIsNone(m['win_rate_pct'])
