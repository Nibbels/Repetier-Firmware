"""Independent arithmetic and boundary checks for the 0xecda return."""
import unittest

from joint import wait_deadline as w


class Deadline(unittest.TestCase):
    def test_levels(self):
        periods = w.cadence()
        self.assertEqual(periods,list(range(6002,51018,3001)))
        for i,t in enumerate(periods):
            # The signed comparison must retain all four bytes.
            self.assertEqual(w.retry(-65535,65535,i),t+65535)
            self.assertEqual(w.retry(w.stamp.MAX,65535,i),65536)
            self.assertEqual(w.retry(t-1000,999,i),1000)
            self.assertEqual(w.retry(t-1000,1000,i),1001)
            self.assertEqual(w.retry(t-1000,1001,i),1002)
        for level in (-1,16):
            self.assertRaises(AssertionError,w.ticks,level)

    def test_first_top(self):
        self.assertEqual(w.first(0),3000)
        for i,t in enumerate(w.cadence()):
            for age in (-65535,0,t-3000,t-2999,t,0xffffff):
                for p in (0,2998,2999,3000,65535):
                    due = w.retry(age,p,i)
                    self.assertEqual(due,max(p+1,t-age))
                    self.assertEqual(w.first(due)==3000,p>=2999 or age<=t-3000)
        self.assertEqual(w.first(w.retry(3003,2998,0)),2999)
        self.assertEqual(w.first(w.retry(3003,2999,0)),3000)

    def test_actual_edge(self):
        for p in range(65536):
            # Negative stamp, optionally followed by one 3000 TOP credit.
            age = w.stamp.account(-p,3000,False)
            self.assertEqual(age,3001-p)
            self.assertEqual(w.retry(-p,2999,0),6002+p)
            self.assertEqual(w.retry(age,2999,0),3001+p)
        twice = w.stamp.account(3001,3000,False)
        self.assertEqual(w.first(w.retry(twice,1000,0)),1001)

    def test_tx_bound(self):
        for key,t,c,q,late in (('recent',1387,1609,1869,2054),
                              ('broad',1408,1588,1848,2033)):
            self.assertEqual(w.limits()[key],dict(earliest=t,tx=c,sample=q,deadlineSample=late))
            for x,elapsed in ((c,0),(q,61+199),(late,61+384)):
                self.assertEqual(elapsed+3000-x-4,t)
                self.assertLess(elapsed+3000-(x+1)-4,t)
            for counter in range(c+1):
                # The chosen phase lies before the deadline. The 128
                # clamp cannot rescue a one-tick-short request here.
                p = counter+84+625+4
                age = w.age_limit(counter,t)
                self.assertLess(p+128,counter+t+4-1)
                self.assertEqual(w.first(w.retry(age,p,0))-counter-4,t)
                self.assertEqual(w.first(w.retry(age+1,p,0))-counter-4,t-1)
            self.assertRaises(AssertionError,w.age_limit,c+1,t)
        for t in range(1,1409):
            self.assertEqual(w.bound(t)['tx']+t,2996)
            self.assertEqual(w.age_limit(2996-t,t),3002)


if __name__=='__main__':
    unittest.main()
