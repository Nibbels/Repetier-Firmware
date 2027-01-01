"""Check the B fixed point against direct enumeration of service counts."""
from unittest import TestCase
from parallel.d import grant_grid as g, grant_wire


class GrantGrid(TestCase):
    def test_self_consistency(self):
        for base in range(1,32769):
            want = next(base+j*232 for j in range(10)
                        if base+j*232 <= (j+1)*4096)
            self.assertEqual(g.earliest(base),want)
        self.assertEqual(g.earliest(8192-232),8192)
        self.assertEqual(g.earliest(8192-232+1),8425)

    def test_all_cuts_and_tie(self):
        self.assertEqual(g.check()['threeOfSeventeen']['through'],363)
        for clear in (True,False):
            for r,i in ((0,0),(1,0),(0,1),(2,0),(1,1),(0,2)):
                for n in range(3,25):
                    row = g.bound(n,3,regular=r,idle=i,clear=clear)
                    old = grant_wire.bound(n,3,regular=r,idle=i)
                    self.assertGreaterEqual(row['through'],old['through'])
                    for k in range(n-2):
                        base = 6698+r*285+i*397+219+82*k
                        # Count due dates directly, latest first phase.
                        prior = max(0,(k-1)*640+1)
                        for j in range(10):
                            s = base+232*j
                            stop = max(prior,s if clear else 0)
                            if j>=len(range(4096,stop,4096)):
                                break
                        self.assertGreaterEqual(s,row['through']+640*k)
                        if k==row['k']:
                            self.assertLess(s,row['through']+1+640*k)

    def test_pending_and_scope(self):
        self.assertEqual(g.bound(16,3,regular=2,clear=False)['through'],465)
        self.assertEqual(g.bound(16,3,regular=2)['through']-640,57)
        self.assertRaises(ValueError,g.bound,2,3)
        self.assertRaises(ValueError,g.bound,16,3,clear=1)
        self.assertRaises(ValueError,g.earliest,0)
