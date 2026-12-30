from unittest import TestCase

from joint import wait_rxcruisetimer as c


class CruiseTimer(TestCase):
    path = dict(head=163,full=1622,anchor=[575,629],afterProbe=115)

    def test_partition(self):
        for k in range(488,913):
            keys = c.group(k)
            self.assertEqual(len(keys),4 if k==702 else 2)
            self.assertEqual(keys[0],{488:'limitLong',489:'steadyLong',702:'oldLong'}.get(k,'long'))
        self.assertIn('newShort',c.group(702))
        for k in (487,913,702.0):
            self.assertRaises(ValueError,c.group,k)

    def test_strict_guards(self):
        self.assertEqual(c.interval(self.path,1072,1220,9451),(1643,11748))
        for field,n in (('head',380),('afterProbe',128),('full',9452),('anchor',[532,629])):
            self.assertRaises(ValueError,c.interval,self.path|{field:n},1072,1220,9451)
        self.assertRaises(ValueError,c.interval,self.path,1072,1220,30471)

    def test_earliest(self):
        paths = {key:self.path|{'anchor':[687 if key.startswith('old') else
                 705 if key.startswith('new') else 575,763]}
                 for k in (488,489,490,702) for key in c.group(k)}
        expected = c.advance(2221647,paths,1220,9451)
        self.assertEqual(expected[702],2573249)
        self.assertEqual(expected[913],2920034)
        del paths['oldShort']
        self.assertRaises(KeyError,c.advance,2221647,paths,1220,9451)

    def test_reports(self):
        for name,pin in c.PINS.items():
            self.assertRaises(ValueError,c.s.load,name,b'{}\n',pin)
