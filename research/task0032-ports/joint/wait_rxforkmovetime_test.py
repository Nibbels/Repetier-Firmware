from unittest import TestCase

from joint import wait_rxforkmovetime as mt


class ForkMoveTime(TestCase):
    def test_flag_separation(self):
        self.assertEqual(mt.distance('pulse'),[2553,2616])
        self.assertEqual(mt.distance('turn'),[2761,2824])
        self.assertRaises(ValueError,mt.distance,'held')

    def test_completed_cooldown(self):
        row=mt.charges(1251)
        self.assertEqual(row['off'],5428)
        self.assertEqual(row['held'],5451)
        self.assertEqual(row['afterTurn'],13323)
        self.assertLess(mt.charges(1050)['afterTurn'],row['afterTurn'])
        self.assertRaises(ValueError,mt.charges,1252)
        self.assertRaises(ValueError,mt.deadline,0,3,1000,('pulse','off'))
        self.assertRaises(ValueError,mt.deadline,0,1,1000,('turn','pulse'))

    def test_chain_restart(self):
        def price(gap):
            return mt.separated({8101:dict(low=gap)},[8100,8102],[8100,8102],dict(held=5451))
        self.assertEqual(price(7922)[0]['afterReturn'],2471)
        self.assertRaises(ValueError,price,7921)

    def test_reversal_inside_owner(self):
        def timing(delay=1251,minimum=1880,after=0):
            q=dict(full=4570,minimum=100,anchor=[572,622],head=163,afterProbe=115,
                   read=[1683,1836],arm=[1709,1862],minAfterRead=minimum,
                   old=[194,230,232,345,402,404],fresh=[170,171,172,345,402,404],
                   ret=[215,217,218,219,220,221])
            from unittest.mock import patch
            with patch.dict(mt.m.SCHEDULE,{275:(8107,8108)}):
                shape=dict(first=8107,stop=8108,steps=[dict(x=8107,kinds=['turnNew','turnOld'],period=3043)],
                           positive=[],reverse=8107,nextT=27623724,through=27627334+after)
                cut=dict(nextT=27623724,mask=517,nextA=None,lead=14,pending=0,flags=0,
                         compa=[[27598938,27598938,27599106]])
                return mt.bounds(275,shape,dict(turnNew=q,turnOld=q),cut,delay)
        row=timing()
        self.assertEqual(row['excluded'],27627335)
        self.assertEqual(row['bookings'][8107]['room'],254)
        self.assertEqual(row['bookings'][8107]['read'],27625407)
        self.assertRaises(ValueError,timing,1251,1626)
        self.assertRaises(ValueError,timing,1251,1880,1)
