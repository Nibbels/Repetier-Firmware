"""Independent prefix and inclusive phase boundaries at the first ready TX."""
import unittest
from joint import ready_age as s


class Entry(unittest.TestCase):
    def test_histories(self):
        # Forward expansion over service orders. Track age since the
        # first A returned separately from total time. Replace the B
        # maximum if an O is appended to the same prefix.
        for r,age,pwm in ((5,691,1523),(6,968,1206)):
            checked = s.envelope(age,pwm,r)['latest']
            todo = [('',0,0)]
            top = [0]*len(checked)
            while todo:
                path,elapsed,last = todo.pop()
                n = len(path)
                now = elapsed+s.OWN[n]
                top[n] = max(top[n],now)
                self.assertLess(now+pwm,4032)
                self.assertLess(now+age,r*640)
                if n+1==len(checked):
                    continue
                if 'A' not in path or now-last>=2321:
                    todo.append((path+'A',elapsed+231,now+231))
                if 'O' not in path:
                    todo.append((path+'O',elapsed+85-(109 if 'B' in path else 0),last))
                if 'B' not in path:
                    todo.append((path+'B',elapsed+(728 if 'O' in path else 837),last))
                if path.count('R')<r:
                    todo.append((path+'R',elapsed+82,last))
            self.assertEqual(checked,top)

    def test_edges(self):
        for r,age,pwm in ((5,691,1523),(6,968,1206)):
            self.assertRaises(AssertionError,s.envelope,age+1,pwm,r)
            self.assertRaises(AssertionError,s.envelope,age,pwm+1,r)
        self.assertEqual(s.envelope()['deepEnd'],2231)

    def test_no_a(self):
        for age in (0,128,256,512,1024,1206,1385,1523):
            for pc,first in ((s.THIRD,3175-age),(s.STEP,2918-age)):
                self.assertEqual(s.no_a(pc,age),first)
                mask = s.possible(first)
                self.assertEqual(mask.bit_count(),4*(3864-first))
                for overflow in range(1,16385):
                    next_b = 1+(overflow+63)%4096
                    self.assertEqual(bool(mask & (1<<(overflow-1))),first<=next_b<=3863)
        self.assertRaises(AssertionError,s.no_a,s.STEP,1524)
        self.assertRaises(AssertionError,s.no_a,0xec24,511)


if __name__=='__main__':
    unittest.main()
