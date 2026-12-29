"""Neuberechnung aller drei Stopp-Paare und Prüfung des Geltungsbereichs."""
import unittest
from unittest.mock import patch

from joint import fgwait_stop as stop
from joint.timer_test import CAPS, COMMON, model


def fixture(tx=84):
    base = model()
    rows = {0x27452:(4,5,431,433,435,437,439),0x27458:(2,428,430,432,434,436,438),
            0x2745a:(1,427,429,431,433,435,437)}
    origins = {0xe7f4:(1,686,692,698,863,946,1373),0xe7f6:(685,691,697,862,945,1372,1378)}
    costs = {0xe7f4:{1:506},0xe7f6:{0:505}}
    return ('broad',tx,1,dict.fromkeys(stop.PAIRS,COMMON),rows,{},*base[6:8],
            origins,base[9],costs,{},*base[12:])


class Stop(unittest.TestCase):
    def test_orders(self):
        for tx,counts in ((84,[340,336,324]),(74,[300,296,284])):
            case = fixture(tx)
            def run(proof):
                return stop.front.summarize(case,{},verify=True,evaluate=proof.rectangles)[0]
            before = run(stop.timer_retire.Proof(CAPS))
            self.assertEqual([before[k].bit_count() for k in sorted(before)],counts)
            self.assertFalse(run(stop.Proof(CAPS)))
            # The general price on rejection is insufficient, even
            # with the separate bound on the successful branch.
            with patch.object(stop,'REJECT',tuple(range(426,440,2))):
                self.assertEqual(run(stop.Proof(CAPS)),before)

    def test_prefix(self):
        case = fixture()
        proof = stop.Proof(CAPS)
        for key,base in (((0xe7f6,0x27452),510),((0xe7f4,0x27458),508)):
            extra = {when for _,_,when,*_ in proof.timelines(case,key,{})}
            self.assertIn((2,base),extra)
        with self.assertRaises(AssertionError):
            proof.rectangles(case,(0xe7f6,0x27458),{})
        case[4][0x27452] = (5,6,431,433,435,437,439)
        with self.assertRaises(AssertionError):
            proof.rectangles(case,(0xe7f6,0x27452),{})

    def test_tail(self):
        self.assertEqual(stop.tail(2,945),(2761,3464,3547))
        for i in range(2,7):
            self.assertLessEqual(max(stop.tail(i,945)),3547)
        for args in ((1,945),(2,946),(7,945)):
            with self.assertRaises(AssertionError):
                stop.tail(*args)


if __name__=='__main__':
    unittest.main()
