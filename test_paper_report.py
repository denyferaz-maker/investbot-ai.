import unittest
from paper_report import metrics, report

class ReportTests(unittest.TestCase):
    def test_empty(self):
        s={'cash':500}
        self.assertEqual(metrics(s)['closed'],0)
        self.assertIn('N/D',report(s))
    def test_trade(self):
        s={'cash':509.79,'history':[{'date':'2026-12-18','equity':510},{'date':'2026-12-21','equity':509.79}], 'orders':[{'date':'2026-12-18','side':'BUY','ticker':'X','qty':1,'price':100},{'date':'2026-12-21','side':'SELL','ticker':'X','qty':1,'price':110}]}
        m=metrics(s)
        self.assertAlmostEqual(m['realized'],9.79)
        self.assertEqual(m['wins'],1)
        self.assertAlmostEqual(m['profit'],9.79)
        self.assertGreater(m['drawdown'],0)

    def test_benchmark(self):
        from paper_report import benchmark
        self.assertIsNone(benchmark({'history':[{}]}))
        self.assertAlmostEqual(benchmark({'history':[{'ibov_close':100},{'ibov_close':105}]}),5)
