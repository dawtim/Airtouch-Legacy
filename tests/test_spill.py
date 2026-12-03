import importlib.util
from pathlib import Path
import unittest
spec=importlib.util.spec_from_file_location('spill',Path(__file__).resolve().parents[1]/'custom_components/airtouch_legacy/spill.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class TestSpill(unittest.TestCase):
    def setUp(self):
        self.g=m.parse_groups('[{"weights":{"2":30,"3":40,"6":30},"minimum":35,"spill":[3]}]')
    def test_zero(self): self.assertEqual(m.allocate([0,100,0,0,0,100],self.g)[2],0)
    def test_round_up(self): self.assertEqual(m.allocate([0,50,0,0,0,0],self.g)[2],50)
    def test_manual(self): self.assertEqual(m.allocate([0,100,80,0,0,100],self.g)[2],80)
    def test_insufficient(self):
        self.g[0]['minimum']=50
        with self.assertRaises(ValueError): m.allocate([0]*6,self.g)
    def test_overlap(self):
        import json
        with self.assertRaises(ValueError): m.parse_groups(json.dumps(self.g*2))
