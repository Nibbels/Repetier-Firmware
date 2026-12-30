from pathlib import Path
import sys
from unittest import TestCase

from joint import wait_rxnextcut as n, wait_rxpostcut_test as early


class NextCut(TestCase):
    def test_energy(self):
        for at,old,new,delay in [(6877687,8522,8522,1878),(7355838,7522,7491,2132),
                (7372862,7337,7306,2186),(7384573,7211,7180,2224),(7590407,6821,6821,2346)]:
            row = n.cadence(at)
            self.assertEqual((row['completed'],row['rate'],row['delay']),(old,new,delay))
            self.assertLess((old+new)*(delay-1),32000000)
            self.assertGreaterEqual((old+new)*delay,32000000)
        self.assertEqual(n.cadence(7372862)['energy']-n.cadence(7384573)['energy'],4*457140)
        for at in (0,6877687.0,7590408):
            self.assertRaises(ValueError,n.cadence,at)

    def test_wrap(self):
        self.assertEqual(n.WRAP,7297562)
        before = dict(at=7203085,wrap=n.WRAP-n.TURN,cleared=-1,flags3=12,mask3=2,
                      mask5=0,targets=[10719,10731])
        n.thermal(before)
        after = before|dict(at=7372862,wrap=n.WRAP,cleared=7308400)
        n.thermal(after)
        for k,v in dict(wrap=n.WRAP-n.TURN,cleared=n.WRAP-1,flags3=13,mask3=0,
                        mask5=2,targets=[10719,10732]).items():
            self.assertRaises(ValueError,n.thermal,after|{k:v})

    def test_schedule(self):
        self.assertEqual([n.CLOCKS[at][0] for at in n.PRIMARY],list(range(77,84)))
        self.assertTrue(all(at<min(n.CLOCKS[at][2:]) for at in n.TIMES))
        self.assertEqual(n.CLOCKS[n.EXTRA[0]][1]-n.CLOCKS[n.PRIMARY[4]][1],4)
        self.assertEqual(n.CLOCKS[n.EXTRA[1]][1]-n.CLOCKS[n.PRIMARY[6]][1],3)


def compare(directory,report):
    rows = report['dispatchers']+report['cuts']+report['extra']
    early.traces(directory,rows)
    for row in rows:
        at = row['at']
        before = report['cuts'][row['packet']-77] if at in n.EXTRA else None
        raw = {k:v for k,v in row.items() if k not in ('step','packet','firstByte')}
        assert n.verify(raw,before)==row
        for key in ('pending','ticks','horizon','counter0','flags3'):
            try:
                n.verify(raw|{key:raw[key]^1},before)
            except (ValueError,AssertionError):
                continue
            raise AssertionError('Accepted changed field',key)


if __name__=='__main__':
    report = n.p.fg.s.load('NEXTCUT',Path(sys.argv[2]).read_bytes(),'2d9da95787289c4416a18d3007bb1ed8f7a03dade47c3c487e4d040cbaeff7df')
    compare(Path(sys.argv[1]),report)
