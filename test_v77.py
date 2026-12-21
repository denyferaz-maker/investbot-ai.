import unittest
import pandas as pd
from adaptive_eval import CONFIGS, regime, evaluate, UNIVERSE
class AdaptiveTests(unittest.TestCase):
    def test_limits(self):
        self.assertEqual(len(CONFIGS),12)
        self.assertTrue(all(0<stop<=.03 and 0<target<=.06 for stop,target,_ in CONFIGS))
        self.assertEqual(len(set(UNIVERSE)),9)
    def test_regimes(self):
        self.assertEqual(regime({'BOVA11.SA':pd.DataFrame({'Close':range(100,180)})}),'bull')
        self.assertEqual(regime({'BOVA11.SA':pd.DataFrame({'Close':range(180,100,-1)})}),'bear')
        self.assertEqual(regime({'BOVA11.SA':pd.DataFrame({'Close':[100]*80})}),'sideways')
    def test_unsafe(self):
        with self.assertRaises(ValueError): evaluate({},[],pd.Series(dtype=float),(.04,.06,.55))
