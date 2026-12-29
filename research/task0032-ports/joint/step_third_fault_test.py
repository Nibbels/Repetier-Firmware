"""X44 #2995, verify every failure order and restore the pending IN branch."""
import unittest
from joint import step_third_fault as y
from joint.step_third_test import CAPS, COMMON, fixture


def faults(tx):
    def runs(n):
        return sum(((1<<n)-1)<<(p-1) for p in (1532,5564,9660,13756))
    c = fixture(tx)
    mask = dict(zip(y.SITES,(runs(tx+140),COMMON,runs(tx+222),COMMON),strict=True))
    pairs = {(y.h.THIRD,p):bits for p,bits in mask.items()}
    table = {
        0x11688:(1,713,715,717,719,720,722),0x1168a:(712,714,716,718,719,721,726),
        0x27810:(1,796,797,798,803,805,807),0x27812:(795,796,797,802,804,806,807)}
    return (*c[:3],pairs,table,{},*c[6:])


class Fault(unittest.TestCase):
    def test_orders(self):
        for tx in (74,84):
            d = 4*(84-tx)
            data = y.qualify(faults(tx),{},CAPS)
            self.assertEqual(data['0x11688'],dict(zero=100-d,marked=0,age=0,flag=0,long=896-d))
            self.assertEqual(data['0x27810'],dict(zero=764-d,marked=0,age=362-d,flag=0,long=1224-d))
            for pc in ('0x1168a','0x27812'):
                self.assertEqual(set(data[pc].values()),{10196})

    def test_positive(self):
        case = faults(84)
        proof = y.h.s.pwmprice.Proof(y.h.s.pwmprice.timer.Proof(CAPS))
        for p in y.IN:
            key = y.h.THIRD,p
            rows = list(proof.timelines(case,key,{}))
            only, = (r for r in rows if y.bad(r,84,COMMON))
            self.assertEqual(only[2],(7,0))
            # Without the forced entry, positive E and flagged Z
            # would still leave failures in the original order.
            for old in (255,364):
                self.assertTrue(y.bad(only,84,COMMON,old=old))
            self.assertTrue(any(i==1 and t[1]-base==198 for b,t,(i,base),*rest in rows))
            if p==0x11688:
                self.assertFalse(y.bad(only,84,COMMON,old=246))
                self.assertTrue(y.bad(only,84,COMMON,old=247))

    def test_age(self):
        result = y.limits()
        self.assertEqual(result['clock'],4905)
        self.assertEqual(result['sampleWithA'],519)
        self.assertEqual(result['ageWithA']+519,512)
        self.assertLess(-8+519,512)
        self.assertLess(519-121,512)
        self.assertLess(519-169+143,512)


if __name__=='__main__':
    unittest.main()
