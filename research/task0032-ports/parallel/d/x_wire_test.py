"""Independent half-open raster and wire-prefix checks."""
import unittest
from parallel.d import x_wire


class TestWire(unittest.TestCase):
    def test_examples(self):
        rows = x_wire.check()['rows']
        self.assertEqual([[r['through'] for r in row] for row in rows.values()],
                         [[671,113,-445],[809,251,-307],[930,372,-186],
                          [1489,931,373],[2169,1611,1053]])
        self.assertEqual(x_wire.bound(16,3),dict(k=13,work=9129,through=809))
        self.assertEqual(x_wire.bound(17,3),x_wire.bound(16,2))
        self.assertEqual(x_wire.bound(16,3,fg=6529)['through'],640)
        self.assertEqual(x_wire.bound(16,3,fg=6528)['through'],639)
        self.assertEqual(x_wire.bound(16,3,kind='base')['through'],840)
        self.assertEqual(x_wire.bound(16,3,kind='extra')['through'],916)

    def test_grid(self):
        for n in range(1,25):
            for m in range(1,n+1):
                for prior in (0,1,2):
                    row = x_wire.bound(n,m,previous=prior)
                    work = []
                    for k in range(n-m+1):
                        raw = 6698+901+680*prior+82*k
                        # Enumerate raster cells, not iterative arrivals.
                        s = min(max(4096*b+1,raw+232*b) for b in range(10)
                                if raw+232*b <= 4096*(b+1))
                        # RX k also requires all B strictly before byte k.
                        s = max(s,raw+232*max(0,(k-1)*640//4096))
                        self.assertGreaterEqual(s,640*k+row['through'])
                        work.append(s)
                    self.assertEqual(work[row['k']],row['work'])
                    self.assertLess(row['work'],640*row['k']+row['through']+1)

    def test_reject(self):
        for args in ((1,0),(2,3),(3,True),(5,1.5)):
            with self.assertRaises(ValueError):
                x_wire.bound(*args)
        for kwargs in (dict(previous=-1),dict(kind='move'),dict(first_a=1),
                       dict(productive=None),dict(fg=False)):
            with self.assertRaises(ValueError):
                x_wire.bound(16,3,**kwargs)
