from unittest import TestCase

from joint import wait_rxpostlease as p


class PostLease(TestCase):
    def test_strict_limit(self):
        old = dict(at=2245911,through=5180601,last=[2071681,2136732],
                   timer3=dict(target=57622,left=[11820,356],guard=5270554,flag=5271834),
                   timer5=dict(target=57846,left=[12074,610],guard=5335578,flag=5336858))
        check = p.extend(old,5270553)
        self.assertEqual(check['timer3']['left'],[11820,5])
        self.assertEqual(check['timer5']['left'],[12074,259])
        self.assertRaises(ValueError,p.extend,old,5270554)
        self.assertRaises(AssertionError,p.extend,old|dict(through=5190601),5270553)

    def test_join(self):
        self.assertEqual(p.END,6779609)
        t3,t5 = p.prior.horizon(p.cut.AT,p.END+p.grid.t.B_MAX,p.TARGETS)
        self.assertEqual((t3['left'],t5['left']),([10054,742],[10117,805]))
        self.assertEqual([t['guard'] for t in (t3,t5)],[6970906,6987034])
        self.assertRaises(ValueError,p.prior.horizon,p.cut.AT,t3['guard'],p.TARGETS)
        self.assertRaises(ValueError,p.prior.horizon,p.cut.AT,p.END,[57622,57846])

    def test_inputs(self):
        self.assertRaises(ValueError,p.samples,[])
        for name,pin in p.PINS.items():
            self.assertRaises(ValueError,p.grid.base.load,name,b'{}\n',pin)
