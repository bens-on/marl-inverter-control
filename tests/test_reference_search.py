import importlib.util
from pathlib import Path
import unittest
import numpy as np
p=Path(__file__).resolve().parents[1]/'scripts/centralized_reference.py'
spec=importlib.util.spec_from_file_location('centralized_reference',p)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class ToyEnvironment:
    def step(self,a):
        error=float(np.sum((a-.5)**2))
        return -error,dict(voltages=[1+error/100],curtailment=0)
class SearchTests(unittest.TestCase):
    def test_search_improves_known_objective(self):
        result=m.search(ToyEnvironment(),[np.zeros((3,2))],'reward')
        self.assertAlmostEqual(result['reward'],0)
        np.testing.assert_allclose(result['actions'],.5)
    def test_best_start_is_preserved(self):
        result=m.search(ToyEnvironment(),[np.full((3,2),.5),np.ones((3,2))],'reward')
        self.assertAlmostEqual(result['reward'],0)

    def test_six_agent_search_updates_every_agent(self):
        result=m.search(ToyEnvironment(),[np.zeros((6,2))],'reward')
        np.testing.assert_allclose(result['actions'],np.full((6,2),.5))
        self.assertAlmostEqual(result['reward'],0)
