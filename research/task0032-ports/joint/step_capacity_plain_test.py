"""Cross-check projected COMPA stages, booking gaps and boundary cases."""
from itertools import product
import unittest

from joint import step_capacity_plain as plain


def timeline(initial,gap,pending,direction,remaining,old,phase):
    # Step through wait, direction and pulse transitions until the last
    # compare. Every period may end in the least favourable divider phase.
    if old is None:
        assert not remaining
        t = 0
        offset = 37
    elif old<=1:
        t = 56+9
        offset = old
    else:
        t = 56
        offset = remaining+1 if remaining else 2
        remaining = 0
    while pending:
        t += 64*offset+phase+4
        sign = 1 if pending>0 else -1
        if remaining:
            offset = remaining+1
            remaining = 0
        elif direction!=sign:
            direction = sign
            offset = 41
        else:
            pending -= sign
            if not pending:
                return t
            offset = 37
        t = max(initial,t+gap)


class Booking(unittest.TestCase):
    def test_owner(self):
        for geometry,sign,pulses,cold,turn in product(
                plain.LIMITS,(-1,1),(1,2),(False,True),(False,True)):
            initial,gap = plain.LIMITS[geometry][-2:]
            latest = max(timeline(initial,gap,sign*pulses,direction,rem,old,phase)
                         for phase in range(1,65)
                         for direction in ((0,-sign) if turn else (sign,))
                         for rem in ((0,36,40) if cold else (0,))
                         for old in (0,1,2,255,None)
                         if old is not None or not rem)
            self.assertEqual(latest,plain.deadline(geometry,pulses,cold=cold,turn=turn))

    def test_spacing(self):
        for n in range(1,129):
            for e in range(1,n+1):
                due = []
                error = 0
                for i in range(n):
                    error -= e
                    if error<0:
                        due.append(i)
                        error += n
                self.assertEqual(due,[j*n//e for j in range(e)])
                self.assertEqual(n-due[-1],(n+e-1)//e)
                for a,b in zip(due,due[1:]):
                    self.assertGreaterEqual(b-a,n//e)

    def test_thresholds(self):
        for geometry,cold,turn in product(plain.LIMITS,(False,True),(False,True)):
            for pulses,row in plain.distances(geometry,cold=cold,turn=turn).items():
                for kind,n in zip(('next','tx','end'),row[1:],strict=True):
                    self.assertGreater(plain.budget(geometry,pulses,n,kind),row[0])
                    self.assertLessEqual(plain.budget(geometry,pulses,n-1,kind),row[0])
        self.assertEqual(plain.distances('XYZ')[2],[5684,7,7,7])
        self.assertEqual(plain.distances('any')[2],[5684,8,8,9])
        self.assertEqual(plain.distances('X',cold=True,turn=True)[1],[6971,8,8,8])
        # Drop the known ECMP edge or incorrectly price the end as an
        # inner slot. The exact seven-slot conclusion then changes.
        self.assertEqual(plain.budget('XYZ',2,7,'end'),5722)
        self.assertLess(plain.budget('XYZ',1,7,'end'),5684)
        self.assertLess(plain.budget('any',2,8,'end'),5684)
        self.assertGreater(plain.budget('any',2,8,'next'),5684)
        # A carry into the very first positive booking requires a new
        # check. Eight slots no longer suffice in the mixed geometry.
        self.assertLess(plain.budget('X',2,8,'next'),
                        plain.deadline('X',2,cold=True,turn=True))

    def test_reject(self):
        for g,n in (('Y',2),('X',True),('XYZ',0),('any',3)):
            self.assertRaises(ValueError,plain.deadline,g,n)
            self.assertRaises(ValueError,plain.budget,g,n,8,'tx')
        self.assertRaises(ValueError,plain.deadline,'X',2,cold=1)
        self.assertRaises(ValueError,plain.budget,'XYZ',2,0,'next')
        self.assertRaises(ValueError,plain.budget,'X',2,3,'other')


if __name__=='__main__':
    unittest.main()
