from unittest import TestCase

from joint import wait_rxforkidleup as p


class ForkIdleUp(TestCase):
    def test_acceleration(self):
        self.assertEqual([p.rate(k) for k in range(1,10)],
                         [676,956,1171,1352,1511,1656,1788,1912,2028])
        self.assertEqual([p.step(k)['period'] for k in (3,7,8)],[12684,8649,8122])
        for k in (3,7,8):
            den=p.rate(k)+p.rate(k+1)
            period=p.step(k)['period']
            self.assertLess((period-1)*den,32000000)
            self.assertGreaterEqual(period*den,32000000)

    def test_no_booking(self):
        row=p.step(3)
        self.assertEqual((row['x'],row['phase'],row['lead']),(8171,19,2))
        self.assertEqual(row['kinds'],['plain'])

    def test_lead_then_base(self):
        a,b=p.step(7),p.step(8)
        self.assertEqual((a['lead'],a['phase'],b['lead'],b['phase']),(4,3,4,30))
        self.assertEqual(a['kinds'],['leadOld','leadNew'])
        self.assertEqual(b['kinds'],['baseOld','baseNew'])
        self.assertGreater(min(a['remaining'],b['remaining']),21)

    def test_scope(self):
        for k in (1,4,6,9,16,True):
            self.assertRaises(ValueError,p.step,k)
        for k in (0,-1,10,True):
            self.assertRaises(ValueError,p.rate,k)
        self.assertRaises(ValueError,p.path,None,'reuse',None,None,None)

    def test_slot_binding(self):
        self.assertEqual(p.SLOT,3496)
        self.assertRaises(ValueError,p.initial,dict(memory='0'*64),bytes(8736),254)
        self.assertRaises(ValueError,p.initial,{},bytes(8704),255)
