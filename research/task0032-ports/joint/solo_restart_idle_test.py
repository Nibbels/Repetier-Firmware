"""Independent boundary checks for the idle E/TX argument."""
from itertools import product
from unittest import TestCase
from joint import solo_restart_idle as idle


class Idle(TestCase):
    def test_idle_ownership(self):
        row = [471,0,0,0,36,0,-1,0,1,7,2823,163,163]
        self.assertEqual(idle.state(row,True),163)
        self.assertRaises(ValueError,idle.state,row,False)
        for i in (*range(2,10),11,12):
            other = row.copy()
            other[i] += 1
            self.assertRaises(ValueError,idle.state,other,True)
        row[9] = 5
        self.assertEqual(idle.state(row,False),163)

    def test_last_pulse(self):
        # A completion exactly at the pulse RETI does not preserve the prefix.
        d = dict(retired=[[0,0,0,0,0,164,-1,0,0,0,0,0,0],[9000,0]],
                 received=[[-2000,0],[3100,0]],reads=[[-2000,-1900,0]],
                 rows={'21':[[71,240,471],[2823,2823,2968]]},
                 book=[[7000]],extruder=[[355,-1,True,0],[386,-1,False,0]])
        samples = [[471,0,0,0,36,0,-1,0,1,7,2823,163,163],
                   [2968,0,0,0,36,0,-1,0,1,5,19207,163,163]]
        r = idle.prefix(d,samples)
        starts = [t for t in range(-640,3101) if 471<t+640<=3100]
        self.assertEqual(r['earliestStart'],min(starts))
        self.assertEqual(r['afterDrainStarts'],sum(t>=0 for t in starts))
        d['rows']['21'][0] = [240,409,640]
        d['extruder'] = [[524,-1,True,0],[555,-1,False,0]]
        samples[0][0] = 640
        self.assertRaises(AssertionError,idle.prefix,d,samples)

    def test_nominal_and_correction_counter_limits(self):
        w = idle.window()
        for c,b in product((1608,1609,1610),range(3000,3005)):
            # Use the earliest possible Z period, even at the last
            # old TIMER1 sample. Four ticks of phase uncertainty.
            p = c+84+610+4
            top = min(3000,max(6002-b,p+1))
            self.assertEqual(top-c-4>w['pendingZ']['last'],
                             c<=w['counter'] and b+c<=w['agePlusCounter'])

    def test_service_order(self):
        w = idle.window()['pendingZ']
        peak = last = 0
        for tx,where in product((61,74,78,84),range(4)):
            for x in range(1,tx+1):
                t = tx+595+392
                for i in range(3):
                    if i==where:
                        t += 145+2
                    if t<x+640*i:
                        break
                    self.assertLess(t+33,x+640*i+1280)
                    self.assertLess(t,1387)
                    if i==0:
                        peak = max(peak,t+33)
                    last = max(last,t)
                    t += 82+2
        self.assertEqual((peak,last),(w['first'],w['last']))
