from unittest import TestCase

from joint import wait_rxrunspan as p


class RunSpan(TestCase):
    def test_expire(self):
        first=20433309
        calendar=p.fg.cut.grid.calendar(20429838,first+15359)
        service=lambda t: dict(service=dict(overflow=t))
        rest=p.remaining(first,calendar,service(1297))
        self.assertEqual(rest[1],[(8599,first+14589,80)])
        self.assertEqual(rest[0],calendar[0])
        self.assertRaises(ValueError,p.remaining,first,calendar,service(1795))
        self.assertRaises(ValueError,p.remaining,first,rest,service(1297))

    def test_join(self):
        model=p.full.Correction(p.x,6004)
        self.assertEqual(model.name(6004,0),'zRoundJoin')
        self.assertEqual({model.name(6005,d) for d in (0,2)},{'keepOld','keepNew'})

    def test_rise(self):
        self.assertEqual(p.x.name(5913,0),'riseJoin')
        self.assertEqual(p.x.trajectory(208)['base'],[])
        self.assertEqual(p.x.trajectory(209)['base'],[5944])
