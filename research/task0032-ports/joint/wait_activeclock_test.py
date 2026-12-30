from unittest import TestCase
from unittest.mock import patch
from joint import wait_activeclock as c


def millisecond_bound(t):
    # Enumerate both the alignment of the first new overflow and
    # every fractional residue. Include one initial unserviced flag.
    services = max(1+(t+phase)//16384 for phase in range(16384))
    return max(services+(r+3*services)//125 for r in range(125))


class Clock(TestCase):
    def test_rollover(self):
        for k in range(7):
            row = c.progress(k)
            cycle = (k+2)*3200512
            ms = millisecond_bound(cycle)
            self.assertEqual(row['completePollMs'],ms)
            self.assertEqual(row['noRetirementMs'],millisecond_bound(6401664))
            self.assertEqual(row['passes'],k<=5)
            self.assertLess(row['retired'],65536)
            for before in (0,0xffffffff,0xffffff20):
                after = (before+ms)%(1<<32)
                self.assertEqual((after-before)%(1<<32),ms)
        for k in (True,-1,12,100000):
            self.assertRaises(ValueError,c.progress,k)

    def test_last_slot(self):
        for size in range(1,9):
            for other in range(56):
                last = max(used+other-(64-size) for used in range(64))
                a = c.ack(size,other)
                self.assertEqual(a['maxRetired'],last)
                self.assertEqual(a['passes'],size+other<=8)
                self.assertEqual(a['ageMs'],c.time.ms_upper(640+(2+last)*3200512))
        for args in ((1,56),(1,True),(False,0),(0,0),(9,0)):
            self.assertRaises(ValueError,c.ack,*args)

    def test_counter_race(self):
        # The first snapshot may be empty after the earlier nonempty
        # test. With no retirements, the next active pair of reads must
        # both see nonempty. An intervening empty poll ends the sequence.
        for n in range(1,64):
            for tail in range(64):
                head = (tail+n)%64
                retired = (tail+n)%64
                self.assertEqual(head,retired)
                for extra in range(64):
                    new = (head+extra)%64
                    self.assertEqual(new!=retired,extra!=0)
        with patch.object(c,'SPAN',3200000):
            self.assertRaises(AssertionError,c.check)
