"""Combine conditions only within the same pair and timing model."""
from unittest import TestCase

from joint import wait_scope as s
from joint.wait_grant_test import sample


class Scope(TestCase):
    def test_quiet_and_short(self):
        for pc,expected in zip(s.SITES,(1095,1089,1),strict=True):
            for tx in (74,84):
                key = pc,s.g.CLI
                case = sample(pc,tx)
                row = s.g.configure(case,key,'quiet')
                stage = 'noWarm' if pc==s.g.WARM else 'noClock'
                result = s.g.replay(row,{},key,stage)
                self.assertEqual(s.window.latest(result,at=1),max(1,expected+tx-84))
                self.assertEqual(case[10][pc],{0:s.g.OLD[pc]})
                self.assertEqual(case[4][s.g.CLI][0],537)

    def test_local_timer(self):
        step,z = (s.STEP,s.g.CLI),(s.Z,s.g.CLI)
        offers = {step:[[1092,1092],[1341,1]],z:[[1095,1496],[1179,1179],[1464,1095]]}
        for t,u,a,d in ((1091,1179,1341,21),(1092,1178,1464,23),
                        (1092,1179,1179,19),(1092,1495,1179,19),(1092,1496,1095,18)):
            r = s.summarize(offers,t,u)
            self.assertEqual((r['firstA'],r['ticks']),(a,d))
        self.assertRaises(AssertionError,s.summarize,offers,1092,1094)
        offers[s.STEP,s.g.PRE] = [[1,1092]]
        self.assertRaises(AssertionError,s.summarize,offers,1092,1496)

    def test_no_fault_credit(self):
        for key in s.g.faults.PAIRS:
            self.assertEqual(s.options(key,[],{},{},{}),[] if key[0]==s.Z else [[1100,1]])
        self.assertRaises(AssertionError,s.options,(s.Z,s.g.CLI),[],{},{},{})

    def test_missing_proof(self):
        key = s.short.REST,0x93aa
        p,q = map(hex,key)
        self.assertRaises(KeyError,s.options,key,[[1321,1]],{},{},None)
        self.assertRaises(AssertionError,s.options,key,[[1321,1]],{},{p:{q:[[1322,1]]}},None)
