"""Warm arbitrary-offer STEP and THIRD boundaries, including positive returns."""
import unittest

from joint import step_motion as m
from joint.step_retry_test import fixture
from joint.step_third_test import CAPS,fixture as third


class Motion(unittest.TestCase):
    def test_age(self):
        row = m.limits()
        self.assertEqual(row,dict(clock=1782,sample=398,age=114,priorTop=1039))
        self.assertEqual(row['clock'],4+2+196+(1+1+9+168)+231+837+3*111)
        self.assertEqual(row['age']+row['sample'],512)
        self.assertLess(row['age']-1+row['sample'],512)
        # Compare upper bound includes all four uncertainty clocks.
        self.assertGreater(row['priorTop'],837+1+196+4)
        self.assertGreaterEqual(837+1+196+4,row['priorTop']-1)
        self.assertEqual(m.fault.limits()['sampleWithA'],row['sample']+121)

    def test_step(self):
        for tx in (74,84):
            data = m.r.step_retry.requirements(*fixture(537,tx),537,clock=m.limits()['clock'],
                                               ready=False)
            self.assertFalse(data['flag'])
            self.assertTrue(all(data[k] for k in ('zero','age','long','marked')))

    def test_third(self):
        proof = m.p.pwmprice.Proof(m.p.pwmprice.timer.Proof(CAPS))
        for tx in (74,84):
            for q in (0xe436,0xf08a,0x2b4f6,*m.CANDIDATES):
                rows = m.c.step_third.requirements(proof,third(tx),(m.s.THIRD,q),{},
                                                   clock=m.any_tx.SHORT,verify=False)
                self.assertEqual(bool(rows['flag']),q in m.CANDIDATES)


if __name__=='__main__':
    unittest.main()
