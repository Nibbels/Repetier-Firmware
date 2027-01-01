"""Negative controls at the exact X44 pair and Timer0 thresholds."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from parallel.d import solo6 as s
from parallel.d import wrap_early_test


class Windows(unittest.TestCase):
    def setUp(self):
        fixture=wrap_early_test.EarlyTests()
        fixture.setUp()
        self.proof=fixture.proof
        self.one=dict(bound=992,ordinary=632,bodies=[853,982,1122],releaseProof=False)

    def test_new_bounds(self):
        row=s.timer_floor.compute(self.proof,self.one)['once']
        self.assertEqual([row[k]['bound'] for k in ('direct','prior','ack')],[3946,3378,14962])
        tighter=s.floor15.compute(self.proof,self.one,dict(samples=[101,175,119],body=113))
        self.assertEqual([tighter[k] for k in ('direct','prior','ack')],[3946,3935,15063])

    def test_bad_predecessor(self):
        with self.assertRaises(ValueError):
            s.floor15.compute(self.proof,self.one,dict(samples=[101,174,119],body=113))
        with self.assertRaises(AssertionError):
            s.timer_floor.compute(self.proof,dict(self.one,ordinary=631))

    def test_admission_change(self):
        self.proof[1][0]+=1
        with self.assertRaises(AssertionError):
            s.timer_floor.compute(self.proof,self.one)

    def test_digest_and_scope(self):
        with TemporaryDirectory() as d:
            p=Path(d)/'data.json'
            good=dict(sha=s.solo6_fg.BUILD,conditional=True,releaseProof=False)
            for updates in ({},{'sha':'3005'},{'conditional':False},{'releaseProof':True}):
                p.write_text(json.dumps({**good,**updates}))
                digest=sha256(p.read_bytes()).hexdigest()
                if updates:
                    with self.assertRaises(ValueError):
                        s.read(p,digest)
                else:
                    self.assertEqual(s.read(p,digest),good)
                with self.assertRaises(ValueError):
                    s.load(p)
