"""X44 #2995, boundaries of the two timer returns before 0xe438."""
import unittest

from joint import wait_resume as r


class Resume(unittest.TestCase):
    def test_orders(self):
        for delay in (*range(65537),100000,0xffffffff):
            nominal = 32768 if delay>>8>=255 else delay
            self.assertEqual(r.first(delay,0),nominal)
            self.assertEqual(r.first(delay,0x10000),nominal)
            self.assertEqual(r.first(delay,2319),min(2319,nominal))
        self.assertEqual(r.first(65279,0),65279)
        self.assertEqual(r.first(65280,0),32768)
        self.assertEqual(r.first(1-1,3000),0)

    def test_requests(self):
        # For a fixed T all orders above the threshold must still work
        # through the discontinuity at 65280. The preceding one must fail.
        for pc,diff in ((r.RESUME,1),(r.LONG,0)):
            for t in (1100,1184,1295):
                for counter in range(32769-4-t):
                    y = r.bound(pc,t,counter)
                    delay = y['minOrder']-diff
                    self.assertEqual(r.first(delay,0)-counter-4,t)
                    self.assertLess(r.first(delay-1,0)-counter-4,t)
                    self.assertGreaterEqual(r.first(65280,0)-counter-4,t)
                    p = counter+84+505+4
                    self.assertLess(p+128,y['top']-1)
                    self.assertEqual(r.d.retry(y['maxAge'],p,0),y['top'])
                    self.assertEqual(r.d.retry(y['maxAge']+1,p,0),y['top']-1)
                self.assertRaises(AssertionError,r.bound,pc,t,32769-4-t)

    def test_split(self):
        prior = r.split_history()
        self.assertEqual(prior['remaining'],4150)
        self.assertEqual(prior['tx'],2843)
        self.assertEqual(prior['top']-prior['tx']-4,1295)
        self.assertEqual(prior['remaining']-prior['minOrder'],7)
        for sample in range(61003):
            uncorrected = 65280-max(32768,sample+128)
            self.assertEqual(r.remaining(65280,0,sample),uncorrected)
            self.assertGreaterEqual(r.remaining(65280,1000,sample),uncorrected)
            self.assertGreaterEqual(uncorrected,4150)
        self.assertEqual(r.remaining(65279,0,61002),0)
        self.assertEqual(r.remaining(65280,0,61003),4149)
        self.assertEqual(r.remaining(3000,2999,1000),1)

    def test_samples(self):
        table = r.limits()
        tests = [('recent1537',1890,2057),('broad1537',1869,2036),
                 ('recent1409',1806,1973),('broad1409',1701,1868)]
        for label,c,probe in tests:
            for pc,offset in ((r.RESUME,6),(r.LONG,0)):
                data = table[hex(pc)][label]
                self.assertEqual(data['tx'],c+6-offset)
                self.assertEqual(data['sample'],probe)
                self.assertEqual(data['deadlineSample'],probe+185)
                self.assertEqual(data['minOrderAtTxLimit'],3000+int(pc==r.RESUME))
                self.assertEqual(data['agePlusTx'],3002+data['tx'])
                for field,dt in (('tx',0),('sample',61+100+offset),
                                 ('deadlineSample',61+285+offset)):
                    self.assertEqual(3000-4+dt-data[field],data['earliest'])
                    self.assertLess(3000-4+dt-data[field]-1,data['earliest'])


if __name__=='__main__':
    unittest.main()
