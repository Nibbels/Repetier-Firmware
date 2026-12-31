from unittest import TestCase

from joint import wait_rxforkmove as m


def lines(ms):
    def line(start,end,e):
        dx=end-start+1
        return dict(start=start,last=end,dx=dx,de=e,advance=147 if dx==31 else 152)
    return {0:[line(6767,6797,3),line(6798,6827,3),None],
            200:[line(7712,7741,3),line(7742,7772,4),None],
            275:[line(8078,8107,4),line(8108,8138,3),None]}[ms]


class ForkMove(TestCase):
    def test_energy(self):
        self.assertEqual(m.energy(8087),6080**2)
        self.assertEqual(m.energy(8088),80*m.D)
        self.assertEqual(m.energy(8107),61*m.D)
        self.assertEqual(m.period(8107),3043)
        self.assertEqual(m.period(8108),3069)
        self.assertRaises(ValueError,m.energy,8113)

    def test_repeated_line(self):
        span=m.trajectory(200,lines(200))
        self.assertEqual(span['joins'],[7741])
        self.assertEqual(span['positive'],[7742,7749,7757])
        self.assertEqual(set(span['period']),{2632})
        self.assertEqual(m.name(7741,255),'roundJoin')
        self.assertEqual(m.name(7742,1),'keepOld')
        self.assertEqual(m.name(7742,2),'keepNew')

    def test_first_tail(self):
        span=m.trajectory(0,lines(0))
        self.assertEqual(span['positive'],[])
        self.assertEqual(span['steps'][-1],dict(x=6797,kinds=['join'],period=2632))
        self.assertRaises(ValueError,m.name,6798,0)

    def test_release(self):
        span=m.trajectory(275,lines(275))
        self.assertEqual(span['base'],[8093,8100,8108])
        self.assertEqual(span['positive'],[8093,8100])
        self.assertEqual(span['reverse'],8107)
        self.assertEqual(m.targets(8093,152,14,0),14)
        self.assertEqual(m.targets(8093,152,14,1),13)
        self.assertEqual(m.targets(8100,152,14,0),13)
        self.assertEqual(m.targets(8107,147,13,-1),12)
        self.assertEqual([m.targets(8108,147,12,p) for p in (-1,0,1)],[12,12,11])

    def test_no_extra_arm(self):
        self.assertEqual(m.name(8107,1),'turnOld')
        self.assertEqual(m.name(8107,2),'turnNew')
        self.assertEqual(m.name(8108,255),'cancel')
        self.assertEqual(m.name(8111,0),'down')
        self.assertRaises(ValueError,m.name,8107,256)
        self.assertRaises(ValueError,m.name,8107,-1)

    def test_corrupt_inputs(self):
        for index,key,value in ((0,'de',3),(1,'advance',152),(1,'last',8139)):
            bad=lines(275)
            bad[index][key]=value
            self.assertRaises(AssertionError,m.trajectory,275,bad)
        self.assertRaises(ValueError,m.geometry,275,dict(n=233,descriptorNow='00'),bytes(8704))
