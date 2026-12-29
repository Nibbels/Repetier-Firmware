"""Local E guards and the first UDR release after COMPA at the heater grant."""
from itertools import product
from unittest import TestCase

from joint import wait_eprice as e

CLEAR = dict(armed=True,expiry=False,inhibit=False,lease_failed=False,fault=False)


class Compare(TestCase):
    def test_wait_and_idle(self):
        for d,p in product((-1,0,1),(-32768,-1,0,1,32767)):
            for w in range(1,255):
                self.assertEqual(e.select(36,w,d,p,**CLEAR),'wait')
            self.assertEqual(e.select(36,0,d,p,**CLEAR),None if p else 'idle')
            for w in (255,256,2**32-1):
                self.assertIsNone(e.select(36,w,d,p,**CLEAR))
        self.assertEqual(e.gates('idle')[0xda22],0xda24)
        self.assertEqual(e.gates('wait')[0xd96e],0xd978)

    def test_zero_is_an_interval(self):
        for d,w,p in product((-1,0,1),(0,40,255,1<<24),(-1,0,1)):
            which = 'zeroUnknown' if d==0 else 'zeroWaiting' if w else 'zeroArmed'
            self.assertEqual(e.select(0,w,d,p,**CLEAR),which)
            self.assertEqual(e.gates(which)[0xd946],0xd9a8)
        self.assertNotEqual(e.select(36,0,1,0,**CLEAR),e.select(0,0,1,0,**CLEAR))

    def test_guards(self):
        for field,value in CLEAR.items():
            for replacement in (not value,None):
                for args in ((36,0,1,0),(36,40,1,0),(0,0,1,0)):
                    self.assertIsNone(e.select(*args,**(CLEAR|{field:replacement})))
        for args in ((-1,36,1,1),(36,2**32,1,1),(36,0,-2,0),(36,0,0,32768),
                     (36,True,0,0)):
            self.assertRaises(ValueError,e.select,*args,**CLEAR)

    def test_first_read(self):
        self.assertEqual(e.PRICES,dict(wait=156,idle=145,zeroUnknown=133,
                                      zeroWaiting=149,zeroArmed=152))
        def first(old,kind):
            return 84+old+394+e.PRICES[kind]+33
        self.assertEqual(first(618,'idle'),1274)
        self.assertEqual(first(618,'wait'),1285)
        self.assertEqual(first(611,'wait'),1278)
        self.assertEqual(first(612,'wait'),1279)
        self.assertEqual(first(613,'wait'),1280)
