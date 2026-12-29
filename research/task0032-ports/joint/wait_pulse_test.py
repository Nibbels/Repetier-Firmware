"""X44. Check coverage of the Timer1 pulse, credit and motor transitions."""
from itertools import product
from unittest import TestCase

from joint import wait_pulse as w


class Pulse(TestCase):
    def test_motor_paths(self):
        bounds = w.bounds()
        expected = dict(ready=(576,624,384,1187,1123),wake=(792,840,600,1403,1339),
                        readyWait=(430,437,200,1038,943),wakeWait=(646,653,416,1254,1159),
                        pending=(484,515,275,888,807),start=(491,522,282,895,814))
        for key,row in bounds.items():
            self.assertEqual(tuple(row[k] for k in ('last','latest','gap','own','sample')),expected[key])
        self.assertEqual(set(bounds),set(expected))
        for args in w.cases():
            kind,slots,probes,_ = w.own(*args)
            self.assertEqual(slots[:3],tuple(range(slots[0],slots[0]+3)))
            self.assertEqual(slots[-5:],tuple(range(slots[-1]-4,slots[-1]+1)))
            self.assertIn(slots[-6]-slots[0],(64,66,68))
            self.assertGreaterEqual(slots[-6],205)
            if kind in ('ready','wake'):
                tail = 499
            elif kind in ('pending','start'):
                tail = 292
            else:
                _,_,state,before,top,_,lag,extra = args
                k = 3001*(2+(state&15 if state>=128 else 15))
                late = before+top+1+probes[1]+lag+extra>=k
                tail = 496+3*(state>=128)+7*late
            self.assertEqual(probes[-1]-slots[-1],tail)

    def test_state_domain(self):
        # A reset and all possible outputs of CmpCadence::emitted.
        states = {15}
        for sign,n in product((0,128),range(16)):
            states.add(sign|max(0,n-1))
        self.assertEqual(states,set(w.STATES))
        for motor,state in product(('ready','wake'),states):
            p = 290 if motor=='ready' else 506
            n = state&15 if state>=128 else 15
            k = 3001*(n+2)
            for b in (k-1,k,102033,102034):
                group,_,probes,post = w.own(0,motor,state,b-p-1001,1000,0)
                self.assertEqual(probes[0],p)
                self.assertEqual(group,motor if b>=k else motor+'Wait')
                expected = 142 if b>=102034 else 128+max(0,n-1)
                self.assertEqual(post,expected if b>=k else state)

    def test_credit_and_elapsed_saturation(self):
        for top in (1000,3000,59999):
            m = (1<<24)-1
            first = (m-top-1,m-top,m-1,m)
            self.assertEqual([w.shift(b,top) for b in first],[0,3,3,-24])
            rows = [w.own(0,'ready',128,b,top,0) for b in first]
            self.assertEqual([r[1][0] for r in rows],[165,168,168,141])
            self.assertEqual([r[2][-1] for r in rows],[1106,1109,1109,1082])
            before = m-top-1-290
            a,b = [w.own(0,'ready',128,before,top,0,lag) for lag in (0,1)]
            self.assertEqual(a[1][0],b[1][0])
            self.assertEqual(a[2][0],b[2][0])
            self.assertEqual(b[1][-1]-a[1][-1],4)
            self.assertEqual(b[2][-1]-a[2][-1],4)

    def test_direction_and_retry(self):
        for args in w.cases():
            kind,slots,q,state = w.own(*args)
            if kind not in ('ready','wake'):
                continue
            turned = w.own(*args[:5],1-args[5],*args[6:])
            self.assertEqual(slots[:-5],turned[1][:-5])
            self.assertEqual(abs(turned[1][-1]-slots[-1]),12)
            self.assertEqual(turned[3],state)
            # At most the five post-edge services can lengthen the
            # interval between the pulse timestamp and the retry test.
            self.assertEqual(q[2]-q[1],410)
            self.assertLess(q[2]-q[1]+5*423+4,6002)
            self.assertGreater(6002+q[1],3000)

    def test_invalid_inputs(self):
        for motor,state,before,top in (('other',0,0,1000),('ready',143,0,1000),
                                       ('wake',15,-1002,1000),('ready',15,w.MAX+1,1000),
                                       ('pending',0,0,61000)):
            self.assertRaises(ValueError,w.own,0,motor,state,before,top,0)
