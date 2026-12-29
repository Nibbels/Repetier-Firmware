"""X44. Check byte-five ordering, FIFO inventory and the resumed foreground."""
from itertools import product
from unittest import TestCase

from joint import wait_suffix as s


class Source:
    """Small callback fixture. The four-image run uses the original receiver."""
    def __init__(self,x,order):
        self.events,self.dropped = [],[]
        self.frames = [dict(start=a,complete=b,value=v) for a,b,v in s.p.frames(x)]
        self.peripheral_first = order
        self.dor = False
        self.pending_read = None

    def event(self,at,kind,i):
        self.events.append((at,kind,i))
        if kind=='start' and self.shift is not None:
            self.dropped.append((at,self.shift['id']))
            self.shift,self.dor = None,True


class Suffix(TestCase):
    def test_times(self):
        r = s.bounds()
        self.assertEqual(r['original'],{2:58,3:22})
        self.assertEqual(r['read4'],[2282,2284,2356,2358,2368,2370])
        for x,turn,defer in product(s.p.OFFSETS,(False,True),(False,True)):
            f = s.p.frames(x)
            at = s.timing(x,turn,defer)
            # From the second Timer1 RETI to CLI, six foreground
            # ticks remain plus the outstanding E, RX and TX services.
            r = s.h.predict(x,turn)
            outside = 231 if not turn and x>=3 else 0
            outside += 82*(1+int(not turn and x>=4))
            outside += 74*(1+int(not turn and x in (2,3)))
            self.assertEqual(at['cli'],r['reti']+6+outside)
            self.assertEqual(at['stop'],at['cli']+366+2*defer+82)
            self.assertLess(at['cli'],f[8][1]-s.p.ZERO)
            self.assertEqual(f[9][0]-f[8][1],32)
            self.assertLess(f[9][0]-s.p.ZERO,at['read'])
            self.assertLess(at['stop'],f[9][1]-s.p.ZERO)

    def test_changed_inventory(self):
        rx = s.observer(Source)(1,True)
        rx.reads = [dict(id=i) for i in range(8)]
        rx.fifo,rx.shift = [dict(id=8)],None
        when = rx.frames[9]['start']
        rx.event(when-32,'complete',8)
        self.assertIsNone(rx.snapshot)
        rx.event(when,'start',9)
        self.assertEqual(rx.events,[(when-32,'complete',8),(when,'start',9)])
        self.assertEqual(s.check_start(rx,original=False),1)
        self.assertEqual(rx.snapshot[1],((4,),None,3,None,False))
        self.assertEqual(rx.snapshot[1],rx.snapshot[2])

    def test_original_inventory(self):
        for x,defer,order in product(s.p.OFFSETS,(False,True),(False,True)):
            rx = s.observer(Source)(x,order)
            when = rx.frames[9]['start']
            read = s.p.ZERO+2111+2*defer
            lost = x<=4+2*defer+order
            if lost and when==read:
                rx.pending_read = (when,when-1,6)
            rx.reads = [dict(id=i,readComplete=read) for i in range(7-int(lost))]
            rx.fifo = [dict(id=i-int(lost)) for i in (7,8)]
            rx.shift = dict(id=8) if lost else None
            rx.event(when,'start',9)
            if lost:
                rx.reads.append(dict(id=6,readComplete=read))
            self.assertEqual(s.check_start(rx,original=True),2+lost)
            self.assertEqual(rx.dropped,[(when,8)] if lost else [])

    def test_boundaries(self):
        for defer in (False,True):
            self.assertFalse(s.p.eligible('reti',(),defer))
            self.assertTrue(s.p.eligible('nop',(),defer))
        for bad in (0,-1,True,11,1.0):
            self.assertRaises(ValueError,s.timing,bad,False,False)
        self.assertRaises(ValueError,s.timing,1,1,False)
        self.assertRaises(ValueError,s.timing,1,False,0)
