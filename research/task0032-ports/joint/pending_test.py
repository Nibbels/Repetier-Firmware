"""Integrity checks for the compact post-supplement inputs."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import zlib

from joint import pending as p


class Pending(unittest.TestCase):
    def test_roundtrip(self):
        mask = (1<<16383)|7
        def case(k,v):
            return [*k,[[42,70,hex(v)]],{70:[2,4]}, {},[],[], {},[],{42:{0:14}}, {},3,2]
        data = [[[case(k,mask),case(k,1)] for k in sorted(p.cache.CASES)],
                {70:[[2,4],[4,6]]},{42:[8,9]}]
        raw = p.cache.encode(data)
        with patch.object(p,'DIGEST',sha256(raw).hexdigest()):
            values,split,caps = p.restore(raw)
            self.assertEqual(split,{70:((2,4),(4,6))})
            self.assertEqual(caps,{42:(8,9)})
            for k,(a,b) in values.items():
                self.assertEqual(k,a[:3])
                self.assertEqual(a[3],{(42,70):mask})
                self.assertEqual(b[3],{(42,70):1})
                self.assertEqual(a[10][42][0],14)
            with self.assertRaises(ValueError):
                p.restore(raw.replace(b'0x1',b'0x3'))

    def test_framing(self):
        compressed = zlib.compress(b'[]')
        with TemporaryDirectory() as d:
            path = Path(d)/'candidate'
            for data in (compressed[:-1],compressed+compressed,compressed+b'0',compressed):
                path.write_bytes(data)
                with self.assertRaises(ValueError):
                    p.read(path)

    def test_changed_pairs(self):
        sample = dict(model=['broad',84,1])
        with self.assertRaises(AssertionError):
            p.group(([(1,2,3),(1,2,3)],{},{},sample,sample))
        with self.assertRaises(AssertionError):
            p.project({}, {}, {}, {'models':[]}, {'models':[]}, 1)


if __name__=='__main__':
    unittest.main()
