"""Both branches and both sides of the CLI and Timer3 limits."""
from unittest import TestCase
from unittest.mock import patch

from joint import wait_stop as w
from joint.wait_fault_test import sample


class Stop(TestCase):
    def test_bounds(self):
        for tx in (74,84):
            case,_ = sample(tx)
            original = case[4].copy()
            split = {w.MOTION:((648,653,655,656,660,662,664),(648,653,655,657,659,661,663))}
            out = w.audit(case,split)
            self.assertEqual(list(out['limits'].values()),[v-tx for v in (621,628,635,636,650,654)])
            self.assertIn('bedZeroValid',out['both']['due'])
            self.assertEqual('validNoDir' in out['both']['due'],tx==74)
            self.assertEqual('bedZeroIdle' in out['both']['due'],tx==74)
            self.assertEqual('validNoDirIdle' in out['both']['due15'],tx==74)
            self.assertEqual('valid' in out['both']['dueOff'],tx==74)
            self.assertIn('valid',out['both']['dueOffNegative'])
            self.assertEqual(out['selected'],[] if tx==74 else [
                [78,618,550],[78,611,557],[78,596,572],[61,618,567],[61,611,574]])
            self.assertEqual(case[4],original)
            self.assertEqual(case[10][w.Z],{0:625})

    def test_branch_boundary(self):
        for tx,kind,old,expected in [(84,'bedZeroValid',618,0),(84,'bedZeroValid',625,10196),
                (84,'validNoDir',618,10196),(74,'validNoDir',618,0),
                (84,'validNoDirIdle',611,10196),(84,'validNoDirIdle',610,0),
                (84,'valid',596,10196),(84,'valid',592,0)]:
            case,_ = sample(tx)
            for p,n in zip(w.STOPS,w.FEES[kind][1:],strict=True):
                bad = w.trial(case,{},p,n,old)
                count = bad.get((w.f.LIMIT,w.f.LIMIT),0).bit_count()
                self.assertEqual(count,expected if p==w.PRESSURE else 0)
                self.assertEqual(w.f.covered(bad,1179,1179),not count)

    def test_both_branches_required(self):
        case,_ = sample()
        key = w.Z,w.PRESSURE
        branches = list(w.faults.heat.variants(case,key))
        for branch in branches:
            with patch.object(w.faults.heat,'variants',return_value=[branch]):
                self.assertRaises(ValueError,w.trial,case,{},w.PRESSURE,544)
        for k in (0,1):
            changed = branches.copy()
            changed[k] = (branches[k][0],1)
            with patch.object(w.faults.heat,'variants',return_value=changed):
                self.assertRaises(AssertionError,w.trial,case,{},w.PRESSURE,597)

    def test_counter(self):
        out = w.horizon((153,13),61,296)
        for ends,mins in zip(out['lastTest'],out['minimum'],strict=True):
            for end,lo in zip(ends,mins,strict=True):
                for phase in range(256):
                    for now in (0,65526,65535):
                        sample3 = (now+(phase+end)//256)&65535
                        for d in (lo,12500):
                            compare = (now+d)&65535
                            self.assertTrue(w.fits(compare-sample3))
                self.assertFalse(w.fits(lo-1-(255+end)//256))
        self.assertFalse(w.fits(12501))
        self.assertFalse(w.fits(-1))
        self.assertRaises(AssertionError,w.horizon,(153,14),61,296)

    def test_reject_mismatch(self):
        case,_ = sample()
        p = w.MOTION
        self.assertRaises(AssertionError,w.trial,case,{},p,590)
        self.assertRaises(AssertionError,w.trial,case,{},p,544,609)
        self.assertRaises(AssertionError,w.trial,case,{},p,544,selected=77)
        self.assertRaises(AssertionError,w.trial,case,{p:[]},p,544)
        self.assertRaises(AssertionError,w.trial,case,{p:[(543,)*7]},p,544)
        case[4][p] = (*w.FULL[p][:-1],604)
        self.assertRaises(AssertionError,w.trial,case,{},p,544)
        case[4][p] = w.FULL[p]
        case[3][w.Z,p] ^= 1
        self.assertRaises(AssertionError,w.trial,case,{},p,544)
