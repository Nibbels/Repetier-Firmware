"""X44 #2995. Independent boundaries for the four prefix quotas."""
from itertools import product
from unittest import TestCase

import networkx as nx

from joint import wait_activequota as q


class ActiveQuota(TestCase):
    def test_arbitrary_restarts(self):
        for short in product((False,True),repeat=9):
            gaps = [230 if flag else 2470 for flag in short]
            t = sum(gaps)
            n = len(gaps)+1
            r = sum(short)
            self.assertGreaterEqual(q.quota(t,r)[0][0],n)
        # Three short steps in an abstract ledger cannot be assigned
        # only one arm. This is not a trace of physically feasible actions.
        self.assertLess(q.quota(3*230,1)[0][0],4)
        self.assertEqual(q.quota(2470,2)[0][0],4)
        self.assertEqual(q.quota(2469,2)[0][0],3)

    def test_arm_cut(self):
        start,exit_ = (0xe5ba,0),(0x2ee76,0)
        table = {q.ARM:(4,'sts','0x006E, r19')}
        g = nx.DiGraph()
        for i in range(19):
            g.add_edges_from([(start,(0x2ee6a,i,0)),((0x2ee6a,i,0),(q.ARM,i,0)),
                              ((q.ARM,i,0),exit_)])
        def check(graph):
            q.arms(graph,start,table,dict(gateEntry='0xe7a0'),set(graph))
        check(g)
        for dest in (exit_,(0x2ee6a,0,0),(0x2ee6c,0,1)):
            changed = g.copy()
            changed.add_edge((0x2ee6a,0,0),dest)
            self.assertRaises(AssertionError,check,changed)

    def test_flag_edges(self):
        for first in range(256):
            flags,gap = q.geometry(64,first)
            self.assertEqual(gap,4096)
            self.assertEqual(flags,list(range((first%64+1)*64,16385,4096)))
        for step in (1,32,63,65,255):
            self.assertLess(q.geometry(step)[1],4096)
        for i,p in enumerate((2470,4096,16384,640)):
            for n in (1,2,3,33,513):
                a,b = (q.quota(n*p+x)[0][i] for x in (-1,0))
                self.assertEqual(a+1,b)
                self.assertEqual(b,(1,2,2,4)[i]+n)

    def test_missed_grid(self):
        # Even with arbitrary acknowledgement and update delays, only
        # one flag can be stored. Model every possible update on every
        # tick, including updates without a preceding B.
        for start in range(0,256,32):
            states = {(start,True):0}
            for k in range(768):
                after = {}
                for (ocr,old),n in states.items():
                    for new in (ocr,(ocr+64)%256):
                        flag = old or k%256 in (ocr,new)
                        for take in range(1+flag):
                            key = new,flag and not take
                            after[key] = max(after.get(key,0),n+take)
                states = after
                self.assertLessEqual(max(states.values()),q.quota(k*64)[0][1])

    def test_adc_misses(self):
        # Independent dynamic program, arbitrary initial count, skipped
        # samples and first publication. Reset count only on publication.
        rows = [0]*32
        for n in range(1,258):
            rows = [max(rows[0]+576,rows[31]+1102)]+[
                max(a,b)+576 for a,b in zip(rows,rows[1:])]
            self.assertEqual(max(rows),q.pwm_budget(n))
        q.bounds()
        self.assertEqual(q.pwm_budget(33),33*576+2*526)
        self.assertGreater(2*1102,2*839)
        self.assertGreater(1193+576,2*850)

    def test_inputs(self):
        for bad in (None,False,-1,1.0,'1'):
            for fn,args in ((q.quota,(bad,)),(q.quota,(1,bad)),(q.pwm_budget,(bad,)),
                            (q.geometry,(bad,)),(q.geometry,(64,bad))):
                self.assertRaises(ValueError,fn,*args)
        self.assertRaises(ValueError,q.geometry,256)
        self.assertRaises(ValueError,q.geometry,0)
