"""X44. Controls for selecting a foreground occurrence and pricing nested TX."""
from collections import Counter
from types import SimpleNamespace
from unittest import TestCase

from joint import wait_joined as j


class Joined(TestCase):
    def test_sites(self):
        rows = list(j.cases())
        self.assertEqual(len(set(rows)),len(rows))
        self.assertEqual(Counter((z,lag) for dual,lag,pc,ch,z in rows),
                         {(z,lag):12 for z in (-16,0,16) for lag in (1999,2000)})
        for dual in (False,True):
            sites = [(ch,pc) for both,lag,pc,ch,z in rows if both==dual and lag==2000 and z==0]
            self.assertEqual(sites,[(0,p) for p in j.d.HOT]+[(1,p) for p in j.d.SENSOR]*dual)

    def test_nested_only(self):
        c = SimpleNamespace(start=100,back=350,starts=[10,110,220,360],
                            resume={115:0xe7a4,225:0xec1e},pre=(100,31,32,0xb8,10),
                            post=(350,32,32,0x98,-10))
        tr = [(0x29f30,t,False) for t in (79,179,276,429)]
        self.assertEqual(j.nested(c,tr),[(0xe7a4,10,74),(0xec1e,120,61)])
        self.assertRaises(ValueError,j.nested,c,tr[:-1])
        for end in [(350,31,32,0x98,-10),(350,32,32,0xb8,-10),(350,32,33,0x98,-10)]:
            c.post = end
            self.assertRaises(AssertionError,j.nested,c,tr)

    def test_timer_and_tx_entry(self):
        # The first branch resumes at 12 after Timer1. Timer1 resumes at 212 after TX.
        c = SimpleNamespace(start=101,back=501,target=12,diff=0,resume={115:212},
                            top=[(160,61000),(301,47338)],stamps=[270])
        tr = [(10,100,True),(j.T1,106,False),(210,109,True),(j.TX,115,False)]
        prices = {(10,12):1,(j.T1,210):3,(210,212):1}
        def cost(p,q):
            return prices[p,q]
        j.reprice(c,tr,cost)
        for pos in (0,2):
            changed = tr.copy()
            p,t,on = changed[pos]
            changed[pos] = p,t-1,on
            self.assertRaises(AssertionError,j.reprice,c,changed,cost)
        c.top[0] = 160,3000
        self.assertRaises(AssertionError,j.reprice,c,tr,cost)
