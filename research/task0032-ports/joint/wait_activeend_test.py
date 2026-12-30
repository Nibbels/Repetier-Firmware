import unittest

from joint import wait_activeend as a


class PacketEnd(unittest.TestCase):
    def test_partition(self):
        # Exhaust the exact number of full bins and an arbitrary suffix.
        row = [1940+23*n for n in range(33)]
        base = a.potential(dict(maxForegroundClocksByOpenInstructionCount=row))
        for n in range(2000):
            k,r = divmod(n,32)
            self.assertLessEqual(k*row[32]+row[r],base+a.PRICE*n)
        for bad in (row[:-1],row[::-1],row[:32]+[32*a.PRICE+1]):
            with self.assertRaises(ValueError):
                a.potential(dict(maxForegroundClocksByOpenInstructionCount=bad))

    def test_full_calendars(self):
        for fixed,fg,rx,last in ((13628+64*84,0,None,33456),(1940,400,2,13066)):
            res = a.duration(fixed,fg,rx)
            # Last possible integer cut, not the first failed cut.
            viable = []
            for t in range(2*res['initial']+1):
                i,j,k = 1+t//2470,2+t//4096,2+t//16384
                n = rx if rx is not None else 4+t//640
                b = j*576+526*((j+31)//32)
                if t<=fixed+(i+j+k+n)*fg+231*i+b+85*k+82*n:
                    viable.append(t)
            self.assertEqual(max(viable),last)
            self.assertEqual(res['ticks'],last)

    def test_partial_cut(self):
        reader = dict(wrapper=45,prefix=9,suffix=20,success=3,stale=6,profile=((18,4),(109,61),(131,72)))
        rows = a.head.parts(reader)
        timer = [4*13628,61*13628,2186687]
        lag = a.budget(dict(maxForegroundClocksByOpenInstructionCount=[1940]*33),13628)['afterEnd']
        self.assertEqual(lag,47523)
        self.assertEqual([r['ms'] for r in a.combine(rows,timer,lag)],[11,75,188])
        cut = 194*16384-1-21*640-2911386
        self.assertEqual(a.combine(rows,timer,cut)[2]['ms'],200)
        with self.assertRaises(ValueError):
            a.combine(rows,timer,cut+1)

    def test_nested_and_foreground_arms(self):
        for rearmed in range(10):
            for timers in range(15):
                for net in range(4*timers,4*timers+9):
                    credits = a.PRICE*(rearmed+timers-net)
                    self.assertLessEqual(credits+a.head.charge.RATE*net-631*rearmed+231*rearmed,0)
