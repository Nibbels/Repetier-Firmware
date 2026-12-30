from unittest import TestCase
from unittest.mock import patch
from joint import wait_activeack as ack


class Pending(TestCase):
    def test_sizes_and_age(self):
        cases = {0:(6,1402),15:(7,1602),99:(7,1602),100:(8,1803),273:(8,1803)}
        for line,value in cases.items():
            self.assertEqual(ack.bound(line),value)
        for line in (True,False,None,-1,1,14,274,15.0):
            self.assertRaises(ValueError,ack.bound,line)
        with patch.object(ack.y.gap,'reply',return_value=b'ok 1000\r\n'):
            self.assertRaises(ValueError,ack.bound,100)

    def test_failed_attempt(self):
        # Exhaust the two tail reads separately. Retirements after the
        # capacity sample do not invalidate a rejection or age that sample.
        for s in (6,7,8):
            retired = set()
            for head in range(64):
                for tail in range(64):
                    before = (head-tail)&63
                    for n in range(before+1):
                        free = ((tail+n)%64-1-head)&63
                        if free<s:
                            self.assertGreater(before-n,0)
                            self.assertEqual(before-n,63-free)
                            retired.add(n)
            self.assertEqual(retired,set(range(s)))
            t = (max(retired)+2)*3200512+640
            services = 1+((t+16383)//16384)
            age = max(services+(r+3*services)//125 for r in range(125))
            self.assertEqual(ack.clock.ack(s,0)['ageMs'],age)
            self.assertLess(age,2000)
        self.assertFalse(ack.clock.ack(8,1)['passes'])

    def test_overapproximate_calls(self):
        # The late caller continuation remains when the call target
        # is pruned. A disabled CALL site would instead lose both.
        graph = None,{1:{2},2:set(),3:{4},4:set(),5:set()},{},{1:3}
        self.assertEqual(ack.paths(graph,{1,5},set()),{1,2,3,4,5})
        self.assertEqual(ack.paths(graph,{1,5},{3}),{1,2,5})
        self.assertEqual(ack.paths(graph,{1,5},{1}),{5})
