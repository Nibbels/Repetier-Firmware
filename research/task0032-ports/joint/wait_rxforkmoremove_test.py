from unittest import TestCase

from joint import wait_rxforkmoremove as m


class MoreMove(TestCase):
    def test_retained_lead(self):
        for rate,lead in ((5405,13),(4306,10)):
            for gain in (147,152):
                self.assertEqual(m.classify(rate,lead,gain,False,False),['round'])
                self.assertEqual(m.classify(rate,lead,gain,True,False),['keepNew','keepOld'])
                self.assertEqual(m.classify(rate,lead,gain,False,True),['roundJoin'])

    def test_unchanged_integral_part(self):
        for rate,lead,gain in ((2455,5,152),(2533,5,147),(2947,6,152),
                              (3503,7,147),(3710,8,152)):
            self.assertEqual(m.classify(rate,lead,gain,False,False),['plain'])
            self.assertEqual(m.classify(rate,lead,gain,True,False),['baseNew','baseOld'])

    def test_charge_changes(self):
        self.assertRaises(ValueError,m.classify,5405,14,147,False,False)
        self.assertRaises(ValueError,m.classify,3710,7,152,False,False)
        self.assertRaises(ValueError,m.classify,5405,13,147,True,True)
        self.assertRaises(ValueError,m.classify,3710,8,152,False,True)

    def test_tightest_bound(self):
        q=dict(full=1382,minimum=6,head=163,anchor=[572,626],afterProbe=120)
        steps=[dict(x=x,period=5430,kinds=['plain']) for x in (8288,8289)]
        r=dict(period=[5430]*2,steps=steps,nextT=3434,through=15359,nextA=None,positive=[])
        result=m.pricing({},r,{'plain':q})
        self.assertEqual((result['excluded'],result['margin']),(15430,71))
        self.assertRaises(ValueError,m.pricing,{},r|dict(through=15430),{'plain':q})
        self.assertEqual(m.z.PERIOD,2632)
