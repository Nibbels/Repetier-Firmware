import unittest

from joint import wait_rxtick as w


class TemperatureTick(unittest.TestCase):
    def test_reference(self):
        self.assertEqual(w.account(25460,65,51599,206),dict(
            posted=65,consumed=65,counter=45,maxB=251,maxCounter=296,additional=0,pending=False))
        self.assertEqual(w.END-w.MARK,51599)
        self.assertRaises(ValueError,w.account,25460,64,51599,206)
        self.assertRaises(ValueError,w.account,25460,66,51599,206)

    def test_incomplete_service(self):
        for n in range(390):
            # One partial B is counted even when it cannot have posted yet.
            cutoff = (390-n)*206
            self.assertEqual(w.account(n,0,cutoff-1,206)['maxCounter'],390)
            self.assertRaises(ValueError,w.account,n,0,cutoff,206)
        self.assertRaises(ValueError,w.account,390,0,0,206)
        self.assertRaises(ValueError,w.account,391,0,0,206)

    def test_lost_posts(self):
        # A B may set the Boolean between load, clear and renewal, or
        # while it is already set. A clear can also yield no renewal.
        states = {(0,False,0,0)}  # posts, Boolean, phase, renewals
        for _ in range(14):
            more = set()
            for n,p,phase,r in states:
                self.assertLessEqual(r,n)
                if n==r:
                    self.assertFalse(p)
                    self.assertEqual(phase,0)
                more.add((n+1,True,phase,r))
                if phase==0 and p:
                    more.add((n,p,1,r))
                if phase==1:
                    more.add((n,False,2,r))
                if phase==2:
                    more.add((n,p,0,r))
                    more.add((n,p,0,r+1))
            states |= more
        self.assertIn((2,False,0,1),states)
        self.assertIn((2,True,0,1),states)

    def test_invalid(self):
        for args in ((True,0,1,1),(0,-1,0,1),(0,0,-1,1),(0,0,1,0),(0,0,0,1.0)):
            self.assertRaises(ValueError,w.account,*args)
