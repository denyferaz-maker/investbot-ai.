import unittest
from copy import deepcopy
from dashboard_metrics import dashboard_metrics, cdi_balance, flow_index

FIXTURE={"initial_capital":1000,"cash":1000,"capital_migration_v76":{"amount":500,"after_date":"2026-12-18"},"history":[{"date":"2026-12-17","equity":500,"cash":500},{"date":"2026-12-18","equity":500,"cash":500},{"date":"2026-12-21","equity":1000,"cash":1000},{"date":"2026-12-22","equity":1000,"cash":1000},{"date":"2026-12-23","equity":1000,"cash":1000}]}
class DashboardTests(unittest.TestCase):
    def test_original_snapshot(self):
        d=dashboard_metrics(FIXTURE)
        self.assertEqual((d['capital'],d['equity'],d['profit'],d['return_pct']),(1000,1000,0,0))
        self.assertEqual(list(d['index'].values()),[100]*5)
        self.assertEqual(cdi_balance(FIXTURE,{r['date']:0 for r in FIXTURE['history']}),1000)

    def test_contribution_not_earned_before_flow(self):
        rates={r['date']:.001 for r in FIXTURE['history']}
        expected=(500*1.001+500)*1.001**3
        self.assertAlmostEqual(cdi_balance(FIXTURE,rates),expected)

    def test_last_close_before_contribution(self):
        s=deepcopy(FIXTURE)
        s['history']=s['history'][:2]
        d=dashboard_metrics(s)
        self.assertEqual((d['equity'],d['profit'],d['return_pct']),(1000,0,0))
        self.assertAlmostEqual(cdi_balance(s,{'2026-12-18':.001}),1000.5)

    def test_real_profit_remains(self):
        s=deepcopy(FIXTURE)
        s['history'][-1]['equity']=1010
        d=dashboard_metrics(s)
        self.assertAlmostEqual(d['profit'],10)
        self.assertAlmostEqual(d['return_pct'],1)

    def test_no_migration(self):
        s={'initial_capital':500,'history':[{'date':'2026-12-17','equity':500},{'date':'2026-12-18','equity':510}]}
        self.assertAlmostEqual(dashboard_metrics(s)['return_pct'],2)
        self.assertEqual(cdi_balance(s,{'2026-12-18':0}),500)

    def test_missing_rate(self):
        with self.assertRaises(ValueError): cdi_balance(FIXTURE,{'2026-12-18':.001})

    def test_empty_history(self):
        self.assertIsNone(dashboard_metrics({'history':[],'initial_capital':500})['return_pct'])

if __name__=='__main__': unittest.main()
