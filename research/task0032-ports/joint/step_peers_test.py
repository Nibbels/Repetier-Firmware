"""Common phases, strict RX deadline and both sides of the second match."""
from itertools import product
import unittest

from joint import step_peers as p
from joint.step_retry_test import fixture


def peers(tx):
    proof,c,split = fixture(516,tx)
    pairs = {(p.STEP,k):p.g.COMMON for k in p.PEERS}
    table = {0xe432:(2,3,540,542,544,546,548),0xe434:(1,2,539,541,543,545,547),
             0xe436:(1,521,523,525,527,529,531),0xf08a:(1,421,422,423,428,430,432),
             0x2b4f6:(1,425,426,427,432,434,436)}
    return proof,('recent',tx,1,pairs,table,*c[5:]),split


class StepPeers(unittest.TestCase):
    def test_orders(self):
        for tx in (84,74):
            row = p.qualify(*peers(tx))
            self.assertEqual(list(row['peers']),list(map(hex,p.PEERS)))
            self.assertEqual([v[-1] for v in row['peers'].values()],[0,0,10196,0,0])
            self.assertEqual(row['peers']['0xe432'][1:3],[tx+388,tx+1323])
            self.assertEqual([v[2] for v in row['limits']],
                             [0,10,8,23,10,25] if tx==84 else [0,0,0,13,0,15])
            self.assertEqual(row['noSimultaneousRetry'],0)
            self.assertFalse(row['releaseProof'])
        self.assertRaises(AssertionError,p.qualify,*fixture())

    def test_earlier_service(self):
        # Directly enumerate the prices of earlier B/O/R orders.
        maximum = 0
        for q in range(4):
            prices = {'O':85,'B':(728,837,797,797)[q],'R':82}
            for prev,price in [('T1',96),('B',837),('R',82),('T3',111),('O',85),('TX',84),('',0)]:
                for jobs in product('BOR',repeat=3):
                    if (jobs.count('B')+int(prev=='B')>1 or jobs.count('O')>1 or
                            jobs.count('R')==3 or q and 'B' in jobs and 'O' in jobs):
                        continue
                    total = price+2+196+4+177+sum(prices[j] for j in jobs)
                    maximum = max(maximum,total)
        self.assertEqual(maximum,1491)
        self.assertEqual(p.clocks(),dict(clock=maximum,pwmSpan=3575,afterA=945))
        self.assertLess(maximum+1407+4,3000)
        self.assertRaises(AssertionError,p.clocks,3,4)
        self.assertRaises(AssertionError,p.clocks,2,5)

    def test_second_match(self):
        top,available = p.comparison()
        self.assertEqual((top,available),(866,856))
        # Neither the unconditional lower cost of STEP nor the E
        # lower cost without a Z reservation would prove this.
        self.assertLessEqual(top-169+143,available)
        self.assertLessEqual(top-116+101,available)
        self.assertRaises(AssertionError,p.comparison,143)

    def test_first_deadline(self):
        self.assertEqual(p.deadline(84,271,516),(25,1519))
        self.assertEqual(p.deadline(84,271,516,206)[0],0)
        self.assertEqual(p.deadline(84,271,516,207)[0],1)
        for tx,old,fg in product((84,74),(256,269,271),range(392,517)):
            d,end = p.deadline(tx,old,fg)
            read = tx+old+1+231+fg+168+33
            self.assertEqual(end,read-33+2+3*82)
            self.assertLess(read,1280+d)
            if d:
                self.assertEqual(read,1279+d)

    def test_phase_shift(self):
        for rx,h,expected in ((691,1523,[1663,3618,3624]),(968,1206,[1862,4032,4032]),
                              (223,1523,[366,802,802]),(224,1523,[366,802,907]),
                              (0,0,[224,490,490])):
            rows = [p.profile(84,x,rx,h) for x in (256,269,271)]
            self.assertEqual([v['open'] for v in rows],expected)
            self.assertEqual([v['requireSelection'] for v in rows],[342,355,357])
        # Every actual prefix (including a shorter A than its upper
        # price) has the shifted TOV3 phase used by profile().
        for tx in (84,74):
            cap = [p.grant.cap(tx,271,(r-232)%64) for r in range(64)]
            for a,lost,(first,fg),j in product(range(206,232),range(25),p.grant.RETRY,range(15)):
                event = tx+271+1+a+first+j-lost
                self.assertLessEqual(fg-lost-(231-a),cap[event%64])


if __name__=='__main__':
    unittest.main()
