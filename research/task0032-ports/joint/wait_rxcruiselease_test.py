from unittest import TestCase

from joint import wait_rxcruiselease as p


class CruiseLease(TestCase):
    def test_exact_guards(self):
        for at,initial,guards in ((455030,[51077,51067],[3595034,3600154]),
                                  (2245911,[57622,57846],[5270554,5335578])):
            first = min(guards)
            rows = p.horizon(at,first-1,initial)
            self.assertEqual([r['guard'] for r in rows],guards)
            self.assertEqual([r['flag'] for r in rows],[g+1280 for g in guards])
            self.assertEqual(rows[0]['left'][1],5)
            self.assertRaises(ValueError,p.horizon,at,first,initial)
        # Keep the second deadline. Moving the first one forward must
        # not suppress the Timer5 guard.
        rows = p.horizon(455030,3600153,[51100,51067])
        self.assertEqual(rows[1]['left'][1],5)
        self.assertRaises(ValueError,p.horizon,455030,3600154,[51100,51067])

    def test_later_sample(self):
        for at,end,initial in ((455030,3579065,[51077,51067]),(2245911,5180601,[57622,57846])):
            for start,n in zip(p.START,initial,strict=True):
                base = p.origin(start)-p.v.C
                last = (end-base)//256
                for counter in range((at-base)//256,last+1):
                    target = (counter+12500)&65535
                    self.assertLessEqual(n,counter+12500)
                    self.assertTrue(p.stop.fits((target-last)&65535))
                    self.assertGreaterEqual((target-last)&65535,n-last)

    def test_memory(self):
        m = bytearray(8704)
        for a,c in ((0x71,2),(0x91,4),(0x121,4),(0x7ec,250),(0x4d6,1),(0x88f,1)):
            m[a] = c
        m[0x98:0x9a] = bytes.fromhex('85c7')
        m[0x128:0x12a] = bytes.fromhex('7bc7')
        self.assertEqual(p.fields(m),[51077,51067])
        for a in (0x71,0x73,0x91,0x121,0x7ed,0x4d6,0x88f,0x809,0x9a):
            m[a] ^= 1
            self.assertRaises(ValueError,p.fields,m)
            m[a] ^= 1

    def test_domain(self):
        for a,b,n in ((100,50,[1,2]),(-1,3579065,[51077,51067]),(455030,3579065,[51077]),
                      (455030,3579065,[65536,51067]),(455030,3579065,[52000,51067]),
                      (455030.0,3579065,[51077,51067])):
            self.assertRaises(ValueError,p.horizon,a,b,n)
