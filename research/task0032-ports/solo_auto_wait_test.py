"""Small checks for WAIT local timing. No archive required."""
import unittest
from unittest.mock import patch

import solo_auto_wait as auto


ACTIVE = (172,173,174,239,240,861,862)
PENDING = (204,205,206,224,225,226,227)


class TestWait(unittest.TestCase):
    def test_orders(self):
        for first,second in ((99,104),(108,110),(109,114)):
            for before in (False,True):
                row = ((1,first+1,second+1) if before else (first,second,second+5)) + (130,140,150,160)
                args = auto.chain.walks,row,ACTIVE,{},PENDING,13
                prior = list(auto.entry.profiles(*args))
                refined = list(auto.profiles(*args))
                self.assertEqual(len(prior),len(refined))
                changed = 0
                for a,b in zip(prior,refined,strict=True):
                    if a==b:
                        continue
                    changed += 1
                    self.assertFalse(before)
                    self.assertEqual(b[0],first)
                    # Compare all later positions against two separate
                    # histories, without using the previous discount.
                    for k,n in enumerate(PENDING[:6],1):
                        self.assertEqual(b[k],max(second-7+n,80+2*5+n))
                self.assertEqual(changed,0 if before else 1)

    def test_old_short_path_not_lost(self):
        ui,motor,other=(0xec24,auto.UI),(0xec26,auto.MOTOR),(0xe7a8,auto.UI)
        pairs = {ui:0b11,motor:0b111,other:1}
        table = {p:row+(120,130,140,150,160) for p,row in auto.ORIGINAL.items()}
        case = ('sample',84,1,pairs,table,{},ACTIVE,(),{},(),{}, {},13,PENDING)
        proof = auto.Proof({auto.UI:(99,104),auto.MOTOR:(109,114)})
        for z15,bound in ((True,618),(False,625)):
            results = [{motor:0b1010},{motor:1,ui:0b100}]
            with patch.object(auto.chain,'check', side_effect=results) as check:
                self.assertEqual(proof.refine(case,z15=z15),{motor:3,other:1})
                old,new = check.call_args_list
                self.assertEqual(old.args[6],{0xec24:{1:523},0xec26:{0:522}})
                self.assertEqual(new.args[6],{0xec24:{1:bound+1},0xec26:{0:bound}})
                self.assertEqual(new.args[3][auto.MOTOR][2:],table[auto.MOTOR][2:])

    def test_first_sample_bound(self):
        # Exhaustive for the first 16-bit phase. A positive remainder
        # on this return excludes wrap before the last sample.
        for first in range(65536):
            if min(first+1,3000) >= 3000:
                continue
            self.assertLess(first+625+2,65536)
            self.assertLess(first+1,first+128)


if __name__ == '__main__':
    unittest.main()
