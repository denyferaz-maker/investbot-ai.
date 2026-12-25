import unittest
from monitor_v78 import periods,lines
class MonitorTests(unittest.TestCase):
    def setUp(self):
        self.s={'history':[{'date':'2026-12-18','equity':500,'cash':500},{'date':'2026-12-21','equity':1000,'cash':1000}], 'capital_migration_v76':{'amount':500,'after_date':'2026-12-18'}}
    def test_aporte(self): self.assertEqual(periods(self.s)['Semana'],0)
    def test_missing(self): self.assertIn('CDI e juros hipotéticos: N/D',' '.join(lines(self.s)))
    def test_rates(self): self.assertIn('R$ 1.00',' '.join(lines(self.s,rates={'2026-12-21':0.1})))
    def test_empty(self): self.assertEqual(periods({}),{})
