from unittest import TestCase

from joint import wait_clocks as w


class RX(TestCase):
    def test_idle_criteria(self):
        for age in (200,201,1000,1001):
            for length in (0,1,21):
                # Signed int8: -1 is the normal inactive value.
                for flag in (0,127,128,255):
                    timeout = bool(age>200 and (length or flag<128))
                    self.assertEqual(w.conditions(0,(-age)&w.MASK,0,length,flag),
                                     (timeout,not timeout and age>1000,False))

    def test_busy_criteria(self):
        for age in (0,1,1999,2000,2001):
            self.assertEqual(w.conditions(1,1,(1-age)&w.MASK,0,255),
                             (False,False,age>=2000))

    def test_invalid(self):
        for v in (False,-1,1.0,2**32):
            self.assertRaises(ValueError,w.conditions,v,0,0,0,255)
        self.assertRaises(ValueError,w.conditions,0,0,0,97,255)
        self.assertRaises(ValueError,w.conditions,0,0,0,0,256)


class Clock(TestCase):
    def test_samples(self):
        clock = w.Clock({'17':[[99,100,205]],'23':[[104,105,185]]})
        self.assertEqual(clock.snapshot(80,w.BUSY),(61,0))
        self.assertEqual(clock.snapshot(80,w.IDLE),(54,0))
        # One nested overflow changes the comparison clock but not the sample.
        self.assertEqual(clock.snapshot(210,w.BUSY),(86,0))
        self.assertEqual(clock.millis(210),1)
        self.assertEqual(clock.snapshot(225,w.BUSY),(206,1))
        self.assertEqual(w.verify(clock,[[210,w.BUSY,0,0,0,0,255,1]]),([],1,1))
        for t in (100,110,204,211,216,224):
            self.assertRaises(AssertionError,clock.snapshot,t,w.BUSY)

    def test_several_services(self):
        # 14 foreground cycles, 80 interrupt cycles, 2 foreground, 74 interrupt.
        c = w.Clock({23:[[110,114,194]],26:[[120,196,270]]})
        self.assertEqual(c.snapshot(273,w.BUSY),(100,0))
        self.assertEqual(c.snapshot(280,w.IDLE),(100,0))

    def test_reject_bad_intervals(self):
        for rows in ({23:[[0,100,185]]},{17:[[0,100,160],[0,120,125]]},
                     {17:[[0,100,170]],25:[[0,120,200]]},
                     {17:[[0,100,260]],25:[[0,120,200]],26:[[0,150,210]]}):
            self.assertRaises(AssertionError,w.Clock,rows)

    def test_increment(self):
        timer = [[i*16384,i*16384,i*16384+80+5*(i in (42,84,125))] for i in range(1,126)]
        clock = w.Clock({23:timer})
        self.assertEqual(clock.millis(timer[-1][-1]-1),126)
        self.assertEqual(clock.millis(timer[-1][-1]),128)

    def test_update(self):
        # The old busy timestamp remains visible up to the first store.
        clock = w.Clock({})
        old = (-2000)&w.MASK
        due = [100,w.BUSY,0,0,old,0,255,1]
        update = [1186,w.UPDATE,0,0,old,0,255,0xfffd]
        nextRow = [2400,w.BUSY,0,0,0,0,255,1]
        self.assertEqual(w.verify(clock,[due,update,nextRow]),([(due,update)],0,0))
        for bad in ([due],[update],[due,nextRow],[due,update,due],
                    [due,update[:-1]+[1]],[due,update,nextRow[:4]+[old]+nextRow[5:]]):
            self.assertRaises(AssertionError,w.verify,clock,bad)


class Windows(TestCase):
    def setUp(self):
        self.pub = {n:100*n for n in range(15,271)}
        self.rows = [[100*n+5,w.BUSY,10*n,10*n-1,0,0,255,1] for n in range(14,270)]

    def test_exact_and_upper(self):
        stats = w.windows(self.pub,self.rows)
        self.assertEqual(stats['adjacent'],dict(first=15,last=16,ms=10,upper=19))
        self.assertEqual(stats['five'],dict(first=15,last=20,ms=50,upper=59))
        self.assertEqual((stats['before'],stats['after']),(2369,2379))

    def test_edges(self):
        for bad in (self.rows[1:],self.rows[:-1],self.rows[:2]+self.rows[3:]):
            self.assertRaises(AssertionError,w.windows,self.pub,bad)

    def test_exclude_new_timestamp(self):
        for field,value in ((1,w.IDLE),(3,2679),(5,1),(6,0)):
            last = self.rows[-1].copy()
            last[field] = value
            self.assertRaises(AssertionError,w.windows,self.pub,self.rows[:-1]+[last])
