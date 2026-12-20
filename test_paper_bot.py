import unittest
import pandas as pd
from paper_bot import step, features
class PaperTests(unittest.TestCase):
 def test_trade(self):
  day=pd.Timestamp('2026-12-18')
  t='ITUB4.SA'
  d={t:pd.DataFrame({'Open':[25.], 'Close':[27.]},index=[day])}
  s={'cash':500.,'position':None,'pending':{'side':'BUY','ticker':t},'history':[],'orders':[],'peak':500.,'halt':False}
  step(s,d,day)
  self.assertEqual(s['position']['qty'],3)
  self.assertEqual(s['pending']['side'],'SELL')
  self.assertAlmostEqual(s['cash'],424.925)
  s['halt']=True
  step(s,d,day)
  self.assertIsNone(s['position'])
  self.assertEqual(len(s['orders']),2)
  self.assertAlmostEqual(s['cash'],499.85)
 def test_features(self):
  d=pd.DataFrame({'Close':range(1,101),'Volume':[100]*100})
  x=features(d)
  self.assertAlmostEqual(x.iloc[-1].volume,1)
  pd.testing.assert_frame_equal(x.iloc[:80],features(d.iloc[:80]))
if __name__=='__main__': unittest.main()
