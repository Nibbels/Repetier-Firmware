"""X44 #2995, late B, heater latch, shared foreground and phase boundaries."""
import unittest
from joint import first_lease as first, later_lease as later
from joint import later_again_test as ex, txforward_test as tx

S, P = ex.KEY
PC = hex(S)


class Lease(unittest.TestCase):
    def test_preceding_tx(self):
        for price in (74,84):
            site = first.tx.site(S,tx.WAIT,price)
            self.assertEqual(first.bounds(S,site,price),(1288,1133,858))
            self.assertEqual(first.bounds(first.tx.ready.STEP,first.tx.site(
                first.tx.ready.STEP,tx.STEP,price),price),(1360,1181,1181))
            self.assertEqual(first.bounds(first.q.WARM,
                dict(whole=dict(rx=3,maxElapsed=2364),earliestA=909,vacancy={}),price),
                (1215,909,909))
            with self.assertRaises(AssertionError):
                first.bounds(S,site|dict(whole=dict(maxElapsed=3500,rx=4)),price)

    def test_prior_sync(self):
        for tx_price in (74,84):
            case = ex.example(tx_price)
            mask = ex.COMMON & ~later.pwm.phase.visible(2,1879)
            def need(**flags):
                return later.needed(case,ex.KEY,{},431,mask,**flags)
            self.assertEqual(need(),1238-84+tx_price)
            self.assertEqual(need(sync=True),1110-84+tx_price)
            self.assertLessEqual(need(third=True),636)
            self.assertEqual(case,ex.example(tx_price))
            self.assertEqual(later.needed(case,ex.KEY,{},431,0),1)
            with self.assertRaises(AssertionError):
                later.needed(case,ex.KEY,{},626,mask)

    def test_residual_union(self):
        case = ex.example()
        peer = dict(model=case[:3],sites={PC:dict(earliestA={'offeredWithA':424})},
                    offerBounds={PC:dict(lastWithA=dict(maxElapsed=2217))})
        res = later.qualify(case,{},peer,ex.ROW,[])
        self.assertEqual(res['withA'],1)
        self.assertEqual(res['remaining'],[])
        self.assertEqual(res['bounds'][0][-1],[[False,False,False,1288,1238],
                                             [True,False,False,1133,1110],
                                             [True,True,False,1022,636]])
        # A success in the new branch must not erase a failure in the old one.
        with self.assertRaises(AssertionError):
            later.qualify(case,{},peer,ex.ROW,[ex.SAMPLE])
        peer['offerBounds'][PC]['lastWithA']['maxElapsed'] = 2682
        with self.assertRaises(AssertionError):
            later.qualify(case,{},peer,ex.ROW,[])

    def test_slot_counts(self):
        # Independent check on the maximal number of R after the last A
        # on each side of the final idle slot with no intervening Timer3.
        for own in (174,177):
            for b in (695,850):
                for price in (74,84):
                    for before in range(5):
                        for after in range(5):
                            total = own+b+82*after+price
                            if total+233>=1+640*after:
                                self.assertLessEqual(after,2)
                            if before and 1+(before-1)*640+first.q.MIN_RX>681:
                                continue
                            if total>=1+640*after:
                                self.assertLessEqual(before+after,2)


if __name__=='__main__':
    unittest.main()
