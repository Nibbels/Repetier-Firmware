"""X44. Check grant selection bounds, strict deadlines and N17 pair classes."""
from itertools import product
from unittest import TestCase
from unittest.mock import patch

from joint import wait_slowgrant as s


class SlowGrant(TestCase):
    def test_openings(self):
        broad = {0x1f412:(1,312,313,314),0x1f414:(311,312,313,314),
                 0xe432:(2,3,540,542),0xe434:(1,2,539,541),
                 0xe436:(1,538,540,542),0xe438:(537,539,541,543)}
        recent = broad|{0xe436:(1,517,519,521),0xe438:(516,518,520,522)}
        self.assertEqual(set(broad),set(s.d.BED))
        for pc in broad:
            self.assertEqual(s.openings(pc,False),broad[pc])
            self.assertEqual(s.openings(pc,True),recent[pc])
        self.assertRaises(ValueError,s.openings,0xe434,1)
        self.assertRaises(ValueError,s.openings,0xe430,False)

    def test_priority(self):
        # Place the one A before each RX, or omit it. Stop at RX3.
        for pc,recent,tx,price,tail in product(s.d.BED,(False,True),(74,84),s.CAPS,(483,485)):
            points = s.openings(pc,recent)
            actual = s.gap(tail,points,tx,price)
            paths = []
            for ahead in range(4):
                t = tx+tail
                picks = []
                for i,elapsed in enumerate(points):
                    if i==ahead:
                        t+=price
                    else:
                        picks.append(t+elapsed)
                        t+=82
                paths.append(picks)
            latest = [max(col) for col in zip(*paths,strict=True)]
            self.assertEqual(actual['select'],latest[-1])
            self.assertEqual(actual['reads'],[t+33 for t in latest])
            self.assertEqual(actual['ends'],[t+82 for t in latest])

    def test_strict_limits(self):
        for recent,tx,cost in ((False,74,148),(True,84,159)):
            pts = s.openings(0xe438,recent)
            good = s.gap(485,pts,tx,cost)
            tied = s.gap(485,pts,tx,cost+1)
            self.assertEqual((good['reads'][0],tied['reads'][0]),(1279,1280))
            self.assertTrue(good['covered'])
            self.assertFalse(tied['covered'])
        # 1532 during a running RX is harmless. A tie at selection is not.
        row = s.gap(485,(1,394,396,567),84,231)
        self.assertEqual((row['select'],row['ends'][-1]),(1531,1613))
        self.assertTrue(row['covered'])
        self.assertFalse(s.gap(485,(1,394,396,568),84,231)['covered'])

    def test_partition(self):
        # Use the reached pair pattern and 23 placeholders for other timers.
        timer = {0xe7a8:65,0xec24:167,0xec26:167,0xe8f4:3,0xe8f6:485,0xe802:483}
        short = (0xe436,0xe438,0x1f414)
        for tx,recent in product((74,84),(False,True)):
            data = {(i,0xe438):1 for i in range(23)}
            for pc,sites in ((0xe7a8,short),(0xec24,short),(0xec26,s.d.BED),
                             (0xe8f4,(0xe438,)),(0xe8f6,short),(0xe802,s.d.BED)):
                data.update({(pc,b):2 for b in sites})
            if tx==84:
                data[0xec24,0x1f412] = 20
            reports = [s.sweep(data,timer,recent,tx,c) for c in s.CAPS]
            expected = {(74,False):[0,4,4,4],(84,False):[4,4,4,4],
                        (74,True):[0,0,0,4],(84,True):[0,0,3,4]}
            self.assertEqual([len(r['rest']) for r in reports],expected[tx,recent])
            for r in reports:
                self.assertEqual(r['split'],[23,14 if tx==84 else 13,9])
            self.assertEqual({(p,q) for p,q,n in reports[-1]['rest']},
                             set(product(('0xe802','0xe8f6'),('0xe436','0xe438'))))
            self.assertEqual(reports[-1]['first'],tx+(1267 if recent else 1288))
            self.assertEqual(reports[-1]['third'],tx+(1420 if recent else 1423))
            del data[0xe802,0xe434]
            self.assertRaises(AssertionError,s.sweep,data,timer,recent,tx,231)

    def test_deadline(self):
        self.assertLessEqual(2*(311-163)+(537-368),512)
        row = s.f.deadline(15270+512)
        self.assertEqual((row['elapsed'],row['top'],row['reserve']),(42469,47005,333))
        self.assertEqual(row['maxAge'][15],4012)
        self.assertEqual(s.f.deadline(15270+845)['reserve'],0)
        self.assertRaises(AssertionError,s.f.deadline,15270+846)

    def test_reject_other_activation(self):
        with patch.object(s.f,'inputs',return_value=({},{})), \
                patch.object(s.Path,'read_bytes',return_value=b'{}'):
            self.assertRaises(ValueError,s.check,'root','progress','dispatch','fresh')
