import json
import tempfile
import unittest
from pathlib import Path
import torch
from grid_controller.marl import Actor,ROOT
from grid_controller.experiment import contract,load_policy,read_scenarios

class ExperimentTests(unittest.TestCase):
    def test_fixed_splits_are_disjoint(self):
        data=read_scenarios(ROOT/'configs/scenarios_v1.json')
        self.assertEqual(len(data['splits']['reserved_final']),48)
        self.assertEqual(len(data['splits']['core_evaluation']),36)
    def test_duplicate_scenario_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/'cases.json'
            p.write_text(json.dumps({'splits':{'a':[{'id':'a','load':1,'solar':.5}],'b':[{'id':'b','load':1,'solar':.5}]}}))
            with self.assertRaises(ValueError):read_scenarios(p)
    def test_checkpoint_roundtrip_and_mismatch(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/'actor.pt';actor=Actor()
            checkpoint={'actor':actor.state_dict(),'contract':contract()}
            torch.save(checkpoint,p);loaded,_=load_policy(p)
            x=torch.ones(3,5)
            torch.testing.assert_close(actor.act(x),loaded.act(x))
            checkpoint['contract']['buses']=[1,2,3];torch.save(checkpoint,p)
            with self.assertRaises(ValueError):load_policy(p)
