"""Composition controls for the heater and motion fault bounds."""
from unittest import TestCase,main
from unittest.mock import patch

import solo_auto_revoke as revoke
import solo_auto_faultclock as clock


class Composition(TestCase):
    def test_prefix(self):
        proof={'broad':{0xdc9c:288,0xf08c:447,0x2b4f8:451}}
        old={p:(999,)*7 for p in (0xdc9c,0xdc9a,0xdc98,0xf08c,0xf08a,0xf086,0x2b4f4)}
        case=('broad',84,1,{},old,{})
        rows=revoke.restrict(proof,case)[4]
        self.assertEqual(rows[0xdc9c],(288,293,294,295,296,301,303))
        self.assertEqual(rows[0xdc9a],(1,289,294,295,296,297,302))
        self.assertEqual(rows[0xdc98],(2,3,291,296,297,298,299))
        self.assertEqual(rows[0xf08c],(447,448,449,454,456,458,459))
        self.assertEqual(rows[0xf08a],(1,448,449,450,455,457,459))
        self.assertEqual(rows[0xf086],(2,3,450,451,452,457,459))
        self.assertEqual(rows[0x2b4f4],(2,3,454,455,456,461,463))
        self.assertTrue(all(v==(999,)*7 for v in old.values()))

    def test_existing_limit_or_missing(self):
        proof={'recent':{0xdc9c:261}}
        old={0xdc9c:(200,)*7}
        self.assertEqual(revoke.restrict(proof,('recent',84,1,{},old,{}))[4],old)
        with self.assertRaises(AssertionError):
            revoke.restrict(proof,('recent',84,1,{(0xec26,0xdc98):1},old,{}))

    def test_keep_unknown_timer_and_nontarget(self):
        keys={(pc,p):7 for pc in (0xe7f4,0xe7f6,0xec26) for p in (*clock.SITES,0x246d2)}
        def check(case,key,split,verify):
            self.assertTrue(verify)
            self.assertEqual(case[2],2531)
            self.assertEqual(key[0],0xec26)
            self.assertIn(key[1],clock.SITES)
            return {(800,1000):2,(700,900):4}
        with patch.object(clock.heat,'rectangles',check):
            post=clock.Proof().refine(('broad',84,1,keys))
        self.assertEqual(post,{k:6 if k[0]==0xec26 and k[1] in clock.SITES else 7 for k in keys})
        self.assertTrue(all(v==7 for v in keys.values()))


if __name__=='__main__':
    main()
