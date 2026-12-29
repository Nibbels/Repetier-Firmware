"""Timer1 counter, selection and carry bounds independent of the four AVR archives."""
from itertools import product
from types import SimpleNamespace
from unittest import TestCase

from joint import wait_zbound as z


class EarlierWait(TestCase):
    def test_mask(self):
        for d,last,tenth,n in ((-2,430,430,10),(0,432,432,10),(2,434,433,11)):
            times = z.slots(d)
            self.assertEqual(len(times),n)
            self.assertEqual(times[:3],(165,166,167))
            self.assertEqual((times[-1],times[9]),(last,tenth))
            self.assertEqual(times[-5:],tuple(range(last-4,last+1)))
            self.assertEqual(times[-1]+608,1040+d)
        for d in (1,0.0,False,-3):
            self.assertRaises(ValueError,z.slots,d)

    def test_end_tick(self):
        for d,t in ((-2,1946),(0,1944),(2,1942)):
            self.assertEqual(z.latest(d),t)
            self.assertEqual(928+d+t+128,3000)
            for lag in (0,1934,t,t+1):
                top = max(3000,928+d+lag+128)
                self.assertEqual(top==3000,lag<=t)
                for credit in z.CREDITS:
                    self.assertLess(credit+290+d+lag,51017)
                    self.assertGreater(51017-credit,753+d+lag)

    def test_delay(self):
        lim = z.limits()
        longest = []
        for a,b,o in product(range(2),repeat=3):
            for idle in range(13-a-b-o):
                n = 12-a-b-o-idle
                for tx in range(n+1):
                    work = a*231+b*691+o*111+tx*74+(n-tx)*82
                    longest.append(work+163)
                    if a:
                        self.assertLess(163+434+work-231,2321)
        self.assertEqual(lim['lag'],max(longest))
        self.assertEqual(lim['reti'],max(longest)+1042)
        self.assertLess(lim['reti'],3001)
        self.assertLess(lim['tenth'],3*640)

    def test_carry(self):
        grid = z.grid()
        self.assertEqual(list(grid['matches']),[40-n*3001 for n in range(6,1,-1)])
        self.assertEqual(grid['overflow']+64,grid['pwm'][1])
        self.assertEqual(grid['pwm'][0]-grid['matches'][0],302)
        for cut,tail in zip((-15196,-15174),(206,184)):
            self.assertEqual(grid['matches'][0]+grid['reti']-cut,tail)
            for d in (-2,0,2):
                at = [grid['matches'][0]+t for t in z.slots(d)]
                self.assertLessEqual(at[2]+grid['lag'],grid['oldO'])
                self.assertLessEqual(at[-1]+grid['lag'],grid['oldB'])
                self.assertLess(grid['oldB'],cut)
                self.assertGreaterEqual(sum(t>=grid['pwm'][0] for t in at),5)
        self.assertEqual(grid['carry'],[206,184])

    def test_repeated_b(self):
        grid = z.grid()
        # The flag from 11 is already consumed there. A pending B at
        # any later match is served there before another B can arrive.
        pending = None
        for match in grid['matches']:
            flags = [t for t in grid['pwm'] if match<=t<=match+grid['last']]
            self.assertLessEqual(int(pending is not None)+len(flags),1)
            latest_first_of_last = match+min(z.slots(d)[-5] for d in (-2,0,2))
            pending = next((t for t in grid['pwm']
                            if latest_first_of_last<t<match+3001),None)

    def test_live_state(self):
        c = SimpleNamespace(mem=bytearray(0x2200),r=bytearray(32),sp=0x21d1,
                            return_stack=[0x3fffe],sreg=3)
        before = z.state(c)
        for i in (0x35,0x6e,0x84,0x85,c.sp):
            c.mem[i] = 4
        self.assertEqual(before,z.state(c))
        for i in (0x36,0x6f,0x88,0x208,c.sp+1):
            c.mem[i] = 4
            self.assertNotEqual(before,z.state(c))
            c.mem[i] = 0
        c.r[17] = 1
        self.assertNotEqual(before,z.state(c))

    def test_tenth_not_last(self):
        # Keep the older ACK16 calculation unchanged except for Timer1.
        wall = []
        for k in range(7):
            old = z.chain.wall(k,214)-min(4160,1307*k)
            wall.append(old+min(4*1042,k*(1042-165+433)))
        self.assertEqual(max(wall),11942)
