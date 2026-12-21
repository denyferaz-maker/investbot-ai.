import unittest
from unittest.mock import patch
import pandas as pd
from backtest import backtest

class BacktestTests(unittest.TestCase):
    def test_no_future_rows(self):
        days=pd.date_range('2026-01-01',periods=4)
        data={'X':pd.DataFrame({'Open':[10.]*4,'Close':[10.]*4},index=days)}
        def fake(s,d,day):
            self.assertEqual(d['X'].index.max(),day)
            s['history'].append({'date':str(day.date()),'equity':500.})
        with patch('backtest.step',side_effect=fake):
            result=backtest(data,days[1:3])
        self.assertEqual(result['sessions'],2)
        self.assertEqual(result['metrics']['profit'],0)
