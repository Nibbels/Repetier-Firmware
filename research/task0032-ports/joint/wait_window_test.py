"""One-tick boundary, disjoint phase accounting and prehistory tests."""
from unittest import TestCase

from joint import wait_prefix, wait_window as w
from joint.wait_fault_test import sample
from joint.wait_grant_test import sample as grant


class Window(TestCase):
    def test_strict(self):
        r = w.pulse()
        self.assertEqual((r['firstRead'],r['secondRead'],r['secondReturn']),(1127,1211,1260))
        self.assertEqual((r['tcnt1'],r['agePlusCounter'],r['timer0Steps']),(1817,4819,19))
        self.assertRaises(AssertionError,w.pulse,1178)
        key = w.CLI,w.g.CLI
        case = w.g.configure(grant(w.CLI),key,'quietDue')
        bad = w.fault.faults.independent(w.g.timer.Proof({}).rectangles,case,key,{},verify=True)
        def pending(a,t):
            mask = 0
            for (x,y),bits in bad.items():
                if x>=a and y>=t:
                    mask |= bits
            return mask.bit_count()
        self.assertEqual([pending(1179,1179),pending(1409,1178),pending(1178,1179)],[0,656,664])

    def test_previous_a(self):
        proof = {hex(k):{'pulse':wait_prefix.limits(k,True),'noPulse':wait_prefix.limits(k,False)}
                 for k in (w.NOP,w.CLI)}
        x = w.prefix(proof)
        self.assertFalse(x['pulsenoBO']['sufficient'])
        self.assertTrue(x['pulsenoBOT3']['sufficient'])
        self.assertEqual(x['pulsenoBO']['afterLateA'],1337)
        proof['0xec24']['pulse']['warm']['nextA'] = 85
        self.assertRaises(AssertionError,w.prefix,proof)

    def test_five_faults(self):
        for tx,total in ((74,41106),(84,41146)):
            case,_ = sample(tx)
            value = w.residual(case,{})
            self.assertEqual(value['remaining'],[5,total])

    def test_union(self):
        base = w.pairs(dict(open=[2,10],timerBounds=dict(byPair=[
            ['0xec26','0xe438',2,[[1200,1200],[1300,1]]],
            ['0xe802','0xe438',8,[[1130,1]]]])))
        prices = {'0xec26':{'0xe438':{'due':[[400,2000],[1000,1179]]}}}
        self.assertEqual(w.floors(base,prices,t=1179,stage='due'),
                         {(w.CLI,w.g.CLI):1000,(0xe802,w.g.CLI):1130})
        self.assertEqual(w.floors(base,prices,t=1178,stage='due')[w.CLI,w.g.CLI],1300)
        self.assertIsNone(w.latest([],at=2531))
        row = ['0xec26','0xe438',2,[]]
        for rows in ([row,row],[row]):
            self.assertRaises(AssertionError,w.pairs,dict(open=[2,4],timerBounds=dict(byPair=rows)))
