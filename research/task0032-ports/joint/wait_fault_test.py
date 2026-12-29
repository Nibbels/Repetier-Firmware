"""Both sides of the short-return condition for all twelve fault sites."""
from unittest import TestCase

from joint import wait_fault as w
from joint.timer_test import COMMON, model


def sample(tx=84):
    base = model()
    pairs = w.faults.PAIRS - ({(w.STEP,w.faults.STOP)} if tx==74 else set())
    table = {0x1168a:(712,714,716,718,719,721,726),0x246d0:(589,594,596,598,601,603,605),
             0x27810:(1,796,797,798,803,805,807),0x27812:(795,796,797,802,804,806,807),
             0x33072:(597,598,599,600,601,602,607)}
    costs = {p:{0:t} for p,t in w.faults.TAIL.items()}
    row = {p:base[8][w.g.Z] for p in costs}
    case = (base[0],tx,1,dict.fromkeys(pairs,COMMON),table,{},*base[6:8],row,base[9],costs,{},*base[12:])
    return case,[[hex(p),hex(q),10196,[]] for p,q in sorted(pairs)]


class Limits(TestCase):
    def test_return(self):
        for tx in (74,84):
            case,pairs = sample(tx)
            out = w.audit(case,{},pairs)
            self.assertEqual(len(out),11+(tx==84))
            self.assertEqual(sum(r[2]>r[3] for r in out),5)
            self.assertEqual(min(r[3] for r in out),451-tx)
            self.assertEqual([r[4] for r in out if r[4]!=10196],[4])
            self.assertEqual([r[3] for r in out if r[1]=='0x27810'],[653-tx])

    def test_no_missing_curve(self):
        case,pairs = sample()
        self.assertRaises(AssertionError,w.audit,case,{},pairs[1:])
        before = w.g.Z,w.faults.BEFORE
        case[3][before] ^= 1
        self.assertRaises(AssertionError,w.trial,case,{},before,618)

    def test_no_discount(self):
        case,_ = sample()
        case[4][w.faults.STOP]=(719,720,721,726,728,730,731)
        self.assertRaises(AssertionError,w.trial,case,{},(w.g.Z,w.faults.STOP),364)
