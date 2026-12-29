"""X44. Boundary checks for queue admission in the single-layer V2 job."""
from collections import Counter
from unittest import TestCase
from unittest.mock import patch

from joint import wait_live as live


class Live(TestCase):
    def test_signed_pairs(self):
        # Independent rectangular enumeration, including the zero-target
        # shortcut before the sign test and both ends of each interval.
        for top,down,up,n in ((384,8,38,17694),(230,238,238,57121),(312,320,320,103041)):
            routes = Counter()
            for a in range(-8,top+1):
                for q in range(-8,top+1):
                    if -down<=q-a<=up:
                        if q==a:
                            key = 'settled'
                        elif not q:
                            key = 'zeroTarget'
                        else:
                            key = 'positive' if q>a else 'negative'
                        routes[key] += 1
            r = live.band(-8,top,down,up)
            self.assertEqual(r['pairs'],n)
            self.assertEqual(r['routes'],routes)

    def test_no_wait_requires_an_eligible_route(self):
        for args in ((-9,1,1,1),(-1,385,1,1),(3,2,1,1),(0,1,321,1),(0,1,1,-1)):
            self.assertRaises(ValueError,live.band,*args)
        with patch.object(live.entry,'route',return_value=None):
            self.assertRaises(AssertionError,live.band,0,1,1,1)
        self.assertIsNone(live.entry.route(1,0,False,320))
        self.assertIsNone(live.entry.route(-8,312,True,319))

    def test_offset_limit(self):
        offsets = [live.job.sense.target(i) for i in range(301)]
        self.assertEqual([i for i,y in enumerate(offsets) if y+8<=320],list(range(245)))
        self.assertEqual((offsets[180],offsets[244],offsets[245]),(230,312,314))
        for q,a in ((-8,312),(312,-8)):
            self.assertIn(live.entry.route(q,a,True,320),live.entry.ROUTES)
        for q,a in ((-8,314),(314,-8)):
            self.assertIsNone(live.entry.route(q,a,True,320))
            self.assertTrue(live.job.sense.delays(q,a,True,False))

    def test_changed_layer(self):
        with patch.object(live.job,'check',return_value={'throughN270':{'settledUp':39}}):
            self.assertRaises(AssertionError,live.layer,None)

    def test_slot(self):
        # BREQ for tasks 4/5, CPSE for None, then SBRS on the flags.
        q = live.entry.QUEUE
        tasks = [v for v in range(256)
                 if q[0x31416]==(0x31438 if v==4 else 0x31418)
                 and q[0x3141a]==(0x31444 if v==5 else 0x3141c)
                 and q[0x3141c]==(0x31420 if not v else 0x3141e)]
        flags = [v for v in range(256) if q[0x31422]==(0x31426 if v&128 else 0x31424)]
        self.assertEqual(tasks,[0])
        self.assertEqual(flags,list(range(128)))

    def test_common_phases(self):
        # Enumerate distances until the next O and the B following
        # the previous or next O. The period is 256 timer ticks.
        common = set()
        for o in range(1,16385):
            b = (o+63)%4096+1
            if min(b,o)>=1532:
                common.add(o)
        self.assertEqual(len(common),10196)
        self.assertEqual(common,{t+1 for t in range(16384) if live.rx.COMMON>>t&1})

    def test_margins(self):
        times = (169,171,173,175,178,180,182)
        self.assertRaises(ValueError,live.prices,times[:-1])
        self.assertRaises(ValueError,live.prices,tuple(t+1 for t in times))
        rows = live.prices(times)['tx']
        for tx in (74,84):
            row = rows[str(tx)]
            self.assertEqual(row['firstReturn'],tx+171+231+82)
            self.assertEqual(row['quietRead'],tx+231+max(175+582+85,173+691)+33)
            self.assertGreater(1+6*256,row['beforeRX'])
            self.assertLessEqual(1+5*256,row['beforeRX'])
            last = row['allWithAFrom']-1
            self.assertTrue(live.rx.replay(times,tx,live.rx.s.B,last)[0])
            self.assertFalse(live.rx.replay(times,tx,live.rx.s.B,last+1)[0])
