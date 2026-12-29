"""Reject partial, stale, cross-image or overclaimed timing reports."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from joint import wait_closure as w, wait_history


class Closure(TestCase):
    def records(self,levels):
        return {key:dict(**w.STATUS,builds=list(w.pair.ORDER)) for key in w.PINS
                if levels or key!='levels'}

    def test_inventory(self):
        for levels in (False,True):
            keys = set(w.modules(levels))|{'junction','timer','direct'}
            self.assertEqual(keys,set(self.records(levels)))
            self.assertEqual(len(keys),13+levels)
            self.assertEqual(len({w.PINS[k] for k in keys}),len(keys))
        self.assertEqual(w.digest(w.wait_junction.bounds()),w.PINS['junction'])
        for name in ('prior','bridge'):
            self.assertEqual(w.PINS[name],wait_history.PINS[name])

    def test_stale(self):
        for levels in (False,True):
            data = self.records(levels)
            pins = {k:w.digest(row) for k,row in data.items()}
            with patch.object(w,'PINS',pins):
                self.assertEqual(w.validate(data,levels),pins)
                self.assertRaises(AssertionError,w.validate,{**data,'missing':{}},levels)
                for key in data:
                    self.assertRaises(AssertionError,w.validate,{k:v for k,v in data.items() if k!=key},levels)
                    self.assertRaises(AssertionError,w.validate,{**data,key:dict(data[key],stale=True)},levels)

    def test_status(self):
        for flag,value in w.STATUS.items():
            data = self.records(True)
            data['prior'][flag] = not value
            with patch.object(w,'PINS',{k:w.digest(row) for k,row in data.items()}):
                self.assertRaises(AssertionError,w.validate,data,True)
        data = self.records(True)
        data['timer']['builds'].reverse()
        with patch.object(w,'PINS',{k:w.digest(row) for k,row in data.items()}):
            self.assertRaises(AssertionError,w.validate,data,True)

    def test_fetch_and_build_guards(self):
        self.assertRaises(AssertionError,w.summary,{},[({},[1])]*3,False)
        self.assertRaises(AssertionError,w.summary,{},[({},[1])]*3+[({},[2])],False)
        data = {n:({},[1]) for n in w.modules(False)}
        self.assertRaises(AssertionError,w.summary,{},[(data,[1,2])]*4,False)
        for n in (0,3,5):
            self.assertRaises(ValueError,w.check,'root',*(['input']*n))
        for j in (0,5):
            self.assertRaises(ValueError,w.check,'root',*(['input']*4),jobs=j)

    def test_receipt(self):
        import json
        report = dict(**w.STATUS,builds=list(w.pair.ORDER),modelLossReproduced=True)
        raw = (json.dumps(report,sort_keys=True)+'\n').encode()
        with TemporaryDirectory() as d:
            p = Path(d)/'part.json'
            p.write_bytes(raw)
            self.assertRaises(ValueError,w.read_report,p,'history')
            with patch.dict(w.INPUTS,history=sha256(raw).hexdigest()):
                self.assertEqual(w.read_report(p,'history'),report)
                self.assertRaises(ValueError,w.read_report,p,'levels')
                p.write_bytes(raw.rstrip())
                self.assertRaises(ValueError,w.read_report,p,'history')

    def test_limit(self):
        from joint import wait_limit
        self.assertEqual(w.digest(wait_limit.bounds()),w.LIMIT)
        for jobs in (0,5):
            self.assertRaises(ValueError,w.finish,'root',*(['input']*4),
                              jobs=jobs,history='old',levels='new')
