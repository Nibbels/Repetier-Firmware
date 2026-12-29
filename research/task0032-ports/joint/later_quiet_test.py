"""Small independent checks on the two repeated-TX estimates."""
from itertools import product
import unittest
from joint import later_quiet as q


class Quiet(unittest.TestCase):
    def test_ceiling(self):
        for own,price,sync,third in product(q.OWN.values(),(74,84),(False,True),(False,True)):
            bound = q.deadline(own,price,sync=sync,third=third)
            entries = []
            for b,o,r,h in product(range(4),range(2),range(8),range(1+third)):
                if o and b:
                    continue
                pwm = (739,850,808,808) if sync else (584,695,653,653)
                age = own+pwm[b]+o*87+r*82+h*111
                elapsed = 84+233+age
                if elapsed+price>=1+r*640:
                    entries.append((elapsed,r,age))
            self.assertEqual(bound,dict(elapsed=max(x for x,_,_ in entries),
                                        rx=max(r for _,r,_ in entries),
                                        earliestA=2321-max(y for _,_,y in entries)))

    def test_quiet(self):
        self.assertEqual([q.deadline(t,84)['earliestA'] for t in (174,177,326)],
                         [1288,1285,1136])
        self.assertEqual(q.deadline(174,84,sync=True)['earliestA'],1133)
        self.assertEqual(q.deadline(174,84,sync=True,third=True)['earliestA'],1022)
        with self.assertRaises(AssertionError):
            q.deadline(160,84)

    def test_idle(self):
        for pc,top,expected in ((q.WARM,2681,1089),(q.LONG,2129,1093)):
            bounds = q.suffix(pc,84,top)
            self.assertEqual(bounds['earliestA'],expected)
            t = q.TAIL[pc]
            feasible = []
            for rx,paired in product(range(5),range(2)):
                end = t[2+paired+rx]+(669 if paired else 693)+82*rx
                if end+84>=1+rx*640:
                    feasible.append(75+2478-681-end)
            self.assertEqual(min(feasible),bounds['afterIdle'])
        with self.assertRaises(AssertionError):
            q.suffix(q.WARM,84,2682)


if __name__=='__main__':
    unittest.main()
