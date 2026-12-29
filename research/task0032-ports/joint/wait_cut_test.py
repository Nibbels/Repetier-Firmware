"""X44 #2995, test each joint condition and its immediate counterexample."""
from unittest import TestCase

from joint import wait_cut as w
from joint.wait_fault_test import sample
from joint.wait_grant import Z


class Cut(TestCase):
    def test_selections(self):
        for tx in (74,84):
            case,_ = sample(tx)
            original = case[4].copy()
            out = w.audit(case,{})
            self.assertEqual(out['openINAt783'],108 if tx==74 else 314)
            self.assertEqual((out['maxIN'],out['maxCLI']),(830-tx,628-tx))
            self.assertEqual(case[4],original)
            self.assertEqual(case[10][Z],{0:625})
            self.assertLess(out['maxCLI'],min(w.MINIMUM))
        # Even the shortest TX cannot justify HeatWait at direct CLI
        # solely by lowering its independent foreground duration.
        self.assertGreater(61+w.OLD+w.MINIMUM[2]+33,1279)

    def test_lease(self):
        info = w.horizon(487)
        self.assertEqual((info['lastTest'],info['bedMin'],info['bedMax']),(1269,10,12500))
        self.assertFalse(w.fits(4))
        self.assertTrue(w.fits(5))
        self.assertTrue(w.fits(12500))
        self.assertFalse(w.fits(12501))
        self.assertFalse(w.fits(65535))
        for now in (0,65526,65535):
            for left in (10,12500):
                compare = (now+left)&65535
                for phase in range(256):
                    end = (now+(phase+info['lastTest'])//256)&65535
                    self.assertTrue(w.fits((compare-end)&65535))
        self.assertFalse(w.fits(9-(255+info['lastTest'])//256))

    def test_marker_and_z(self):
        for tx,old,expected in ((74,618,0),(84,618,40),(74,625,28)):
            case,_ = sample(tx)
            ledger = w.trial(case,{},w.IN,756,old)
            self.assertEqual(ledger.get((w.f.LIMIT,w.f.LIMIT),0).bit_count(),expected)
            self.assertEqual(w.f.covered(ledger,w.AT,w.AT),not expected)

    def test_inputs(self):
        case,_ = sample(74)
        self.assertRaises(AssertionError,w.trial,case,{},w.IN,106)
        self.assertRaises(AssertionError,w.trial,case,{},w.CLI,796)
        self.assertRaises(AssertionError,w.trial,case,{w.IN:[]},w.IN,756)
        case[3][Z,w.IN] ^= 1
        self.assertRaises(AssertionError,w.trial,case,{},w.IN,756)
