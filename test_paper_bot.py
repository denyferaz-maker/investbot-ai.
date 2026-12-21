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
 def test_missing_session(self):
  from paper_bot import validate_sessions
  day=pd.Timestamp('2026-12-18')
  with self.assertRaisesRegex(RuntimeError,'ausente'):
   validate_sessions({'X':pd.DataFrame(index=pd.DatetimeIndex([]))},[day])
 def test_daily_loss(self):
  day=pd.Timestamp('2026-12-18')
  t='ITUB4.SA'
  s={'cash':400.,'position':{'ticker':t,'qty':4,'entry':25.},'pending':None,'history':[{'equity':500.}], 'orders':[],'peak':500.,'halt':False}
  step(s,{t:pd.DataFrame({'Open':[25.],'Close':[23.5]},index=[day])},day)
  self.assertTrue(s['history'][-1]['daily_loss'])
  self.assertEqual(s['pending']['side'],'SELL')
 def test_recover_quotes(self):
  from paper_bot import recover_quotes, validate_sessions
  days=pd.date_range('2026-12-17',periods=2)
  old=pd.DataFrame({'Open':[25.],'Close':[26.]},index=days[:1])
  fresh=pd.DataFrame({'Open':[99.,27.],'Close':[99.,28.]},index=days)
  result=recover_quotes('X',old,days,fetch=lambda **kw:fresh.copy())
  validate_sessions({'X':result},days)
  self.assertEqual(result.loc[days[0],'Open'],25.)
  self.assertEqual(result.loc[days[1],'Close'],28.)
 def test_recovery_still_missing(self):
  from paper_bot import recover_quotes, validate_sessions
  days=pd.date_range('2026-12-17',periods=2)
  old=pd.DataFrame({'Open':[25.],'Close':[26.]},index=days[:1])
  result=recover_quotes('X',old,days,fetch=lambda **kw:pd.DataFrame())
  with self.assertRaisesRegex(RuntimeError,'ausente'):
   validate_sessions({'X':result},days)
 def test_rank_insufficient(self):
  from paper_bot import rank_assets
  d=pd.DataFrame({'Open':[25.]*80,'Close':[25.]*80,'Volume':[100]*80})
  r=rank_assets({'X':d})
  self.assertFalse(r[0]['eligible'])
  self.assertIsNone(r[0]['score'])
 def test_cache_exact_date(self):
  from paper_bot import merge_cached, validate_sessions
  days=pd.date_range('2026-12-17',periods=2)
  d=pd.DataFrame({'Open':[25.],'Close':[26.]},index=days[:1])
  cache={'X':{'2026-12-17':{'Open':99.,'Close':99.},'2026-12-18':{'Open':27.,'Close':28.}}}
  result=merge_cached('X',d,days,cache)
  validate_sessions({'X':result},days)
  self.assertEqual(result.loc[days[0],'Open'],25.)
  self.assertEqual(result.loc[days[1],'Close'],28.)
  with self.assertRaisesRegex(RuntimeError,'ausente'):
   validate_sessions({'X':merge_cached('X',d,days,{})},days)
 def test_recovery_expands_window(self):
  from paper_bot import recover_quotes, validate_sessions
  day=pd.Timestamp('2026-12-18')
  calls=[]
  def fetch(**kw):
   calls.append(kw)
   if len(calls)==1: return pd.DataFrame()
   return pd.DataFrame({'Open':[25.],'Close':[26.]},index=[day])
  result=recover_quotes('X',pd.DataFrame(index=pd.DatetimeIndex([])),[day],fetch=fetch)
  validate_sessions({'X':result},[day])
  self.assertLess(calls[1]['start'],calls[0]['start'])
if __name__=='__main__': unittest.main()
