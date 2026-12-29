"""Prüfung der letzten Kombination am Motoraufruf."""
import unittest

from joint import fgwait_retry as retry
from joint.fgwait_motors_test import fixture, SPLIT
from joint.timer_test import CAPS, COMMON


def example(tx):
    base = fixture(tx)
    pc,p = retry.PAIR
    return (*base[:3],{(pc,p):COMMON},*base[4:8],
            {pc:(619,789,800,802,923,1306,1433)},base[9],
            {pc:{1:561,2:563}},{pc:(175,177)},*base[12:])


class Retry(unittest.TestCase):
    def test_orders(self):
        for tx in (74,84):
            case = example(tx)
            old = retry.motors.Proof(CAPS).rectangles(case,retry.PAIR,SPLIT,verify=True)
            self.assertIn(COMMON,old.values())
            self.assertFalse(retry.Proof(CAPS).rectangles(case,retry.PAIR,SPLIT,verify=True))

    def test_boundary(self):
        case = example(84)
        for extra in (3,4):
            tails = {0xe7a8:{1:516+extra,2:518+extra}}
            branch = (*case[:10],tails,*case[11:])
            bad = retry.motors.Proof(CAPS).rectangles(branch,retry.PAIR,SPLIT,verify=True)
            self.assertEqual(bad,{} if extra==3 else {(259,1049):COMMON})
        case[11][0xe7a8] = (174,177)
        with self.assertRaises(AssertionError):
            list(retry.Proof(CAPS).timelines(case,retry.PAIR,SPLIT))


if __name__=='__main__':
    unittest.main()
