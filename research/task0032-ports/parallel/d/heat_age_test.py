"""X44 reservation, periodic tick and ADC separation arithmetic."""
from itertools import product
import unittest

from parallel.d import heat_age as a


class Tests(unittest.TestCase):
    def test_tick_and_renewal(self):
        for delta,limit in ((a.PERMIT,12495),(a.AGE,6250)):
            self.assertEqual(max((delta+p)//256 for p in range(256)),limit)
            self.assertEqual(max((delta+1+p)//256 for p in range(256)),limit+1)
        self.assertEqual((a.PERMIT,a.RENEW),(3198720,1597184))
        for n in range(32,65):
            row=a.window(n,3834)
            self.assertLess(row['readBy'],row['renewBy'])
            # Latest publication visible at the old read. The new read
            # includes publication by the temperature-posting B itself.
            p=row['readBy']//4096
            self.assertEqual(p+3*n,391)
            self.assertEqual((row['readBy']+1)//4096+3*n,392)
            self.assertEqual(row['consumeAfterRead']+row['stampAge'],1600000)

    def test_millis_carry(self):
        for credits in range(1,151):
            high=max(credits+(f+3*credits)//125 for f in range(125))
            self.assertEqual(a.millis_max((credits-1)*16384),high)
        for n in range(32,65):
            r=a.window(n,3834)
            self.assertLessEqual(r['controlMs'],94)
            prior=(391+3*n-1)*4096
            self.assertEqual(a.millis_max(prior+r['senseBy']),150)
            self.assertEqual(a.millis_max(prior+r['senseBy']+1),151)
        self.assertEqual([a.sense_max(n) for n in (32,63,64)],[385024,4096,-8192])

    def test_short_gaps(self):
        def brute(gaps,i,steps):
            if not steps:
                return i
            options=[brute(gaps,i+1,steps-1)]
            if gaps[i]<=(2784 if i==0 else 2424):
                options.append(brute(gaps,i+2,steps-1))
            return max(options)
        for seq in product((2424,2425,2784,2785),repeat=7):
            self.assertEqual(a.advance(seq,2784,2424,4),brute(seq,0,4))
        even=[3834,0]*32+[3834]
        f=lambda t:a.inferred_batch(t,3834,992,632)['batch']
        self.assertEqual(f(even),64)
        self.assertEqual(f([1311]+[0]*64),32)
        self.assertEqual(f([1312]+[0]*64),33)
        self.assertEqual(f([0,1671]+[0]*63),32)
        self.assertEqual(f([0,1672]+[0]*63),33)
        with self.assertRaises(ValueError):
            f([0]*64)
        with self.assertRaises(ValueError):
            f([0]*64+[3835])

    def test_launch(self):
        wide=a.window(64,3834,4281)
        tight=a.window(32,3834,4281)
        self.assertEqual(a.enter(wide,69156,69156,69156),750043)
        self.assertEqual(a.enter(tight,69156,69156,69156),1143259)
        self.assertEqual(a.enter(tight,69156,69156,69156,to_sense=69156),315868)
        self.assertIsNone(a.enter(wide,0,0,0,to_sense=0))
        self.assertEqual(a.enter(wide,0,547590,1597184),0)
        self.assertIsNone(a.enter(wide,0,547591,547591))
        self.assertIsNone(a.enter(wide,0,0,1597185))
        with self.assertRaises(ValueError):
            a.enter(wide,123,100,100)

    def test_costs(self):
        proof=dict(ticks=16,ack=15851,ocr=3946,tail=112,heavy=992,ordinary=632)
        prefix=dict(ocr=111,tick=447,timer3=95,timer5=241,restart=1118)
        row=a.derive(proof,prefix)
        self.assertEqual((row['selection'],row['posting'],row['timer3Low'],row['timer5Low']),
                         (3834,4281,8281,528619))
        for changed in (dict(ack=16384),dict(ocr=4032),dict(heavy=2566),dict(ticks=15)):
            with self.assertRaises(ValueError):
                a.derive(proof|changed,prefix)

    def test_sense_phase(self):
        for f in range(125):
            for pending in (0,1):
                d=a.sense_max(64,pending=pending,remainder=f)
                expected=(8192 if f<=58 else -8192)+16384*(1-pending)
                self.assertEqual(d,expected)
                credits=(d+582*4096)//16384+pending
                self.assertLessEqual(credits+(f+3*credits)//125,150)
                self.assertGreater(credits+1+(f+3*(credits+1))//125,150)
        with self.assertRaises(ValueError):
            a.sense_max(64,remainder=125)
