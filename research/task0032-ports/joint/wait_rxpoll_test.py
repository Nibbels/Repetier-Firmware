"""First-error cuts, phase ties and invalid predecessor histories."""
from unittest import TestCase
from unittest.mock import patch

from joint import wait_rxpoll as p


class RxPoll(TestCase):
    def test_calendar(self):
        full = p.calendar(63)
        b,o = full['b'],full['o']
        self.assertEqual(full['through'],41599)
        self.assertEqual([x['flag'] for x in b],list(range(3473,41600,4096)))
        self.assertEqual([x['flag'] for x in o],[3409,19793,36177])
        self.assertEqual([x['fraction'] for x in o],[107,110,113])
        self.assertEqual([x['count'] for x in b],[23,24,25,26,27,28,29,30,31,0])
        self.assertEqual([x['cycles'] for x in b],[322,322,508,508,322,322,508,508,553,433])
        self.assertEqual([x['quiet'] for x in b],[286,286,355,355,286,286,355,355,517,397])
        self.assertEqual([(x['n'],x['old']) for x in b if x['pub']],[(25472,254)])
        self.assertEqual([x['n'] for x in b if x['frame']],[25473])
        self.assertIsNone(b[-1]['before'])
        for i in range(64):
            cut = p.calendar(i)
            for name in ('b','o'):
                reference = [r for r in full[name] if r['flag']<=640*i+1279]
                self.assertEqual([x['n'] for x in cut[name]],[x['n'] for x in reference])
                for x in cut[name]:
                    older = [k for k in range(i) if x['flag']<640*k]
                    bound = (older[0],older[0]*640+1279-x['flag']) if older else None
                    self.assertEqual(x['before'],bound)
        self.assertFalse(any(r['pub'] for r in p.calendar(54)['b']))
        self.assertIsNone(p.calendar(55)['b'][-1]['before'])
        self.assertIsNone(p.calendar(57)['b'][-1]['before'])
        self.assertEqual(p.calendar(58)['b'][-1]['before'],(57,1518))

    def test_all_phases(self):
        for first in range(65,3763):
            full = p.calendar(63,first)
            for name in ('b','o'):
                for left,right in zip(full[name],full[name][1:]):
                    # At the earliest cut where right is relevant the
                    # predecessor must have an independently older witness.
                    i = max(0,(right['flag']-1279+639)//640)
                    k,lag = p.witness(left['flag'],i)
                    self.assertLess(k,i)
                    self.assertLess(left['flag'],k*640)
                    self.assertLessEqual(lag,1919)
                    self.assertGreater(right['flag']-left['flag']-lag,1792)
        self.assertEqual(p.calendar(63,639)['b'][-1]['n'],25474)
        self.assertEqual(p.calendar(63,640)['b'][-1]['n'],25473)

    def test_tie_and_circularity(self):
        self.assertEqual(p.witness(639,2),(1,1280))
        self.assertIsNone(p.witness(640,2))
        self.assertEqual(p.witness(640,3),(2,1919))
        # Deadline inclusive, warm ADC strictly before its poll.
        with patch.object(p,'WARM',2176):
            self.assertEqual(p.witness(640,3),(2,1919))
        for key,limit in (('WARM',2177),('WARM',26*128),('WRITE',1919)):
            with patch.object(p,key,limit):
                self.assertRaises(AssertionError,p.witness,640,3)
        # One unprotected miss really can move the reset to the heater frame.
        for miss in range(9):
            count = 23
            fired = []
            for j in range(10):
                count += j!=miss
                if count==32:
                    fired.append(j+25464)
                    count = 0
            self.assertEqual(fired,[25473])

    def test_bad_history(self):
        rows = [(100*k,100*k,100*k+1,100*k+10) for k in range(1,65)]
        pubs = [(32,3203,0,1),(64,6404,1,2)]
        self.assertEqual(p.publication_history(pubs,rows),64)
        for bad in (pubs[1:],pubs[:-1],pubs[::-1],
                    [pubs[0],(64,6410,1,2)],[pubs[0],(64,6404,2,2)]):
            self.assertRaises(AssertionError,p.publication_history,bad,rows)

    def test_bounds(self):
        for bad in (True,False,None,-1,64,1.0,'1'):
            self.assertRaises(ValueError,p.calendar,bad)
        for bad in (True,None,0,64,3763,4096,65.0,'65'):
            self.assertRaises(ValueError,p.calendar,63,bad)
