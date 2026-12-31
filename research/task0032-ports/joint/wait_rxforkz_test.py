from unittest import TestCase

from joint import wait_rxforkz as z


def cut(x,t,h):
    return dict(xyz=[x-1372,0,256+h],at=t,z=[256+h,256,0,h,h])


class ForkZ(TestCase):
    def setUp(self):
        self.a=cut(7496,25560430,-7)|dict(nextT=25561956)
        self.b=cut(7497,25563625,-6)|dict(last17=[25561956,25561956,25563624])

    def check(self,lo=25558794,hi=25651736):
        return z.bracket(self.a,self.b,25562875,25562959,-7,lo,hi)

    def test_closest(self):
        self.assertEqual(self.check()['margin'],3162)
        self.assertEqual(self.check()['x'],7497)

    def test_equality_on_either_cut(self):
        self.assertRaises(ValueError,self.check,self.a['at'])
        self.assertRaises(ValueError,self.check,1,self.b['at'])

    def test_pending(self):
        self.b['z'][-1]=-7
        self.assertRaises(ValueError,self.check)

    def test_intermediate_timer(self):
        self.a['nextT']-=1
        self.assertRaises(ValueError,self.check)

    def test_before_mesh_step(self):
        self.a['xyz'][0]-=31
        self.b['xyz'][0]-=31
        self.assertRaises(ValueError,self.check)

    def test_mesh(self):
        values=z.heights()
        for level,x in z.TURN.items():
            self.assertEqual(values[x-6793:x-6791],[level-1,level])
