from unittest import TestCase
from unittest.mock import patch

from joint import wait_activevisits as v


class ActiveVisits(TestCase):
    def test_strict_timer_ownership(self):
        timers = [(0,2,12),(9,14,17),(17,17,20)]
        times = [r[1] for r in timers]
        for t in range(22):
            matches = [i for i,(_,a,b) in enumerate(timers) if a<t<b]
            if matches:
                self.assertEqual(v.owner(t,times,timers),matches[0])
            else:
                with self.assertRaises(ValueError):
                    v.owner(t,times,timers)

    def test_rx_gap_including_ties(self):
        reads = [(2,5,0),(12,13,1),(24,26,2)]
        ends = [r[0] for r in reads]
        for t in range(30):
            for u in range(t,31):
                past = [r for r in reads if r[0]<=t]
                future = [e for e in ends if e>t]
                if (u<=t or not past or any(r[1]>=t for r in past)
                        or any(e<=u for e in future)):
                    with self.assertRaises(ValueError):
                        v.rx_gap(t,u,reads,ends)
                else:
                    self.assertEqual(v.rx_gap(t,u,reads,ends),future[0]-u if future else None)

    def test_all_rises_and_last_per_line(self):
        geometry = v.margins.FLOW.geometry()
        edges,timers,expected = [],[],{}
        for n,size in geometry.items():
            for k in range(1,size+1):
                i = len(timers)
                t = 10*i+2
                timers.append((t-2,t-1,t+5))
                edges.append((t,0,n!=15,True,0x2d660))
                edges.append((t+1,0,n!=15,False,0x2d662))
                edges.append((t+2,1,n!=15,True,0))
                expected[i] = n,k,t,k==size
        times = [r[1] for r in timers]
        d = dict(pulses=edges,commands=[0]*8)
        self.assertEqual(v.pulses(d,times,timers),expected)
        edges[0] = (*edges[0][:-1],0x2d65e)
        with self.assertRaises(AssertionError):
            v.pulses(d,times,timers)
        edges[0] = (*edges[0][:-1],0x2d660)
        edges[3] = (5,*edges[3][1:])
        with self.assertRaises(AssertionError):
            v.pulses(d,times,timers)

    def test_unknown_parent(self):
        with patch.object(v.visits,'run',return_value={'runs':[]}):
            with self.assertRaisesRegex(ValueError,'visit result'):
                v.run(None,None)
