"""Reopen all common X44 phases for the independent heater costs."""
from unittest import TestCase

from joint import wait_grant as g
from joint.timer_test import COMMON, model


def sample(pc,tx=84):
    c = model()
    table = {g.PRE:(1,538,540,542,544,546,548),g.CLI:(537,539,541,543,545,547,549)}
    return (c[0],tx,1,{(pc,p):COMMON for p in table},table,{},*c[6:8],
            {pc:c[8][g.Z]},c[9],{pc:{0:g.OLD[pc]}},{},*c[12:])


class Grant(TestCase):
    def test_quiet_wait(self):
        for tx in (74,84):
            row = sample(g.Z,tx)
            key = g.Z,g.CLI
            self.assertEqual(g.replay(row,{},key,'quietDue'),
                             [[1011+tx,1412+tx],[1095+tx,1095+tx],[1380+tx,1011+tx]])
            self.assertEqual(g.replay(row,{},key,'quiet')[1],[1102+tx]*2)
            self.assertEqual(g.replay(row,{},key,'quietDue')[1][0]+7,1102+tx)
            self.assertEqual(row[10][g.Z],{0:625})
            self.assertEqual(row[4][g.CLI][0],537)
            self.assertEqual(g.replay(row,{},(g.Z,g.PRE),'quietDue')[-1],[1379+tx,1])

    def test_other_sites(self):
        for pc,need in ((g.WARM,1396),(0xe7f6,1351),(0xe802,1345)):
            self.assertEqual(g.replay(sample(pc),{},(pc,g.CLI),'quiet')[-1],[need,1])
            for q in (g.CLI,g.PRE):
                self.assertTrue(any(x<=1409 and t==1 for x,t in
                                    g.replay(sample(pc),{},(pc,q),'noClock')))

    def test_changed_case(self):
        row = sample(g.Z)
        self.assertRaises(ValueError,g.price,0xec24,'due')
        self.assertRaises(ValueError,g.price,g.Z,'warm')
        self.assertRaises(AssertionError,g.price,g.Z,'noWarm')
        self.assertRaises(AssertionError,g.price,g.WARM,'quietDue')
        row[10][g.Z][1]=626
        self.assertRaises(AssertionError,g.configure,row,(g.Z,g.CLI),'quietDue')

    def test_timer3(self):
        r = g.horizon()
        self.assertEqual(r['lastTest'],971)
        self.assertLess(1+256*(65534-r['clearAtTX']),r['lastTest'])
