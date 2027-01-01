"""Fresh E activation on X44. Boundary checks independent of the graph walk."""
from itertools import product
from unittest import TestCase

from parallel.d import arm_current as arm, first_e


def sample():
    return dict(motion=dict(activation=dict(base=(449,458,337), extra=(527,536,335),
                                            lead=(520,529,235)),
                            direct=first_e.DIRECT, tail=[501,499,487], fresh=[202,203,204]),
                compa=dict(spacing=[2470,2544,2744], empty=145),
                ovf=85,rx=(82,33),tx=84)


class Current(TestCase):
    def test_deadlines(self):
        rows = arm.windows(sample())
        self.assertEqual(rows['ifWarmPWM']['first'],1272)
        for tag,read,strict,last in [('537/0',1141,1,1192),('392/333',1331,52,1466),
                                     ('392/282',1280,1,1415)]:
            row = rows['grantAndEarlyB'][tag]
            self.assertEqual((row['read'],row['strictFrom'],row['last']),(read,strict,last))
            self.assertLess(read,strict+1280)
            if strict>1:
                self.assertEqual(read,strict-1+1280)
            self.assertEqual(3000-row['c'][0]-4,last+1)
            self.assertEqual(6002-row['basePlusCount']-4,last+1)

    def test_all_rest_targets(self):
        proof = sample()
        rows = arm.windows(proof)
        for row in [*rows['grantAndEarlyB'].values(),rows['immediateTimer1Grant392']]:
            for (probe,enable,later),rest,delta in product(
                    proof['motion']['activation'].values(),(0,36,40),range(256)):
                counter = row['c'][rest]
                if not rest or delta<=1:
                    ticks = delta if delta<=1 else 2
                    self.assertLess(1+64*(ticks+1),later-3)
                    start = enable+(2470 if rest else 2544)
                else:
                    # First counter tick may occur just after IN ends.
                    start = probe+2+64*(rest+1)
                self.assertGreater(start-counter-4,row['last'])

    def test_immediate_timer1(self):
        row = arm.windows(sample())['immediateTimer1Grant392']
        picks = []
        for pos in range(4):
            t = 84+501+392
            starts = []
            for n in range(3):
                if n==pos:
                    t += 202
                starts.append(t)
                t += 82+(1 if n>=pos else 2)
            picks.append(starts)
        first,second,third = map(max,zip(*picks,strict=True))
        self.assertEqual((first,second,third),(1179,1263,1347))
        self.assertEqual((row['read'],row['reti']),(1212,1429))
        self.assertEqual(row['c'],{0:1650,36:1467,40:1576})
        self.assertIsNone(row['basePlusCount'])

    def test_edges(self):
        proof = sample()
        proof['motion']['activation']['lead'] = (520,529,196)
        with self.assertRaises(AssertionError):
            arm.windows(proof)
        with self.assertRaises(ValueError):
            arm.limits(sample(),3000)
