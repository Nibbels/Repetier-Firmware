import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

from joint import wait_rxreview as review


class Combine(unittest.TestCase):
    def test_exact_record(self):
        obj = {'x':7,'releaseProof':False}
        line = review.encode('shift',obj)
        with patch.dict(review.PINS,{'shift':review.sha256(line).hexdigest()}):
            self.assertEqual(review.accept('shift',line),obj)
            for other in (line[:-1],line+b'\n',line.replace(b'7',b'8'),
                          line.replace(b'false',b'true'),line.decode()):
                with self.assertRaises(ValueError):
                    review.accept('shift',other)

    def test_label_independent_of_hash(self):
        line = review.encode('start',{})
        with patch.dict(review.PINS,{'shift':review.sha256(line).hexdigest()}):
            with self.assertRaises(ValueError):
                review.accept('shift',line)
        self.assertEqual(review.encode('history',{}),b'{}\n')

    def test_proof_set(self):
        rows = {name:{'releaseProof':False} for name in review.PINS}
        for change in ({'extra':{}},{'warm':{}},{'poll':{'releaseProof':0}},
                       {'busy':{'releaseProof':True}}):
            with self.assertRaises(ValueError):
                review.summarize(rows|change)
        with self.assertRaises(ValueError):
            review.join({},*(None,)*6)

    def test_concurrency(self):
        for jobs in (0,-1,6):
            with self.assertRaises(ValueError):
                review.linked(None,None,None,None,jobs)

    def test_assertions(self):
        script = Path(review.__file__).resolve()
        result = subprocess.run([sys.executable,'-O','-B',script,*(['.']*9)],
                                stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                                env=os.environ.copy())
        self.assertNotEqual(result.returncode,0)
        self.assertIn(b'Use assertions',result.stderr)
        self.assertEqual(result.stdout,b'')
