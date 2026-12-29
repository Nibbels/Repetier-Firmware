from itertools import product
from unittest import TestCase
from unittest.mock import patch

from joint import wait_arrival as a


class Arrival(TestCase):
    def test_deadlines(self):
        for t,expected in ((0,(0,0)),(1920,(2,0)),(1952,(3,0)),(1953,(3,1)),
                           (5792,(9,6)),(5793,(9,7)),(5908,(9,7)),(34168,(22,19))):
            self.assertEqual(a.cutoff(t,22),expected)
        # With no new detected start the completed shift byte may stay.
        self.assertEqual(a.cutoff(5908,9),(9,6))
        for args in ((True,22),(5908,0),(5908,5.0)):
            self.assertRaises(ValueError,a.cutoff,*args)

    def test_all_clean_backlogs(self):
        # Adversarial old FIFO, any number of reads between events. Keep
        # only lossless paths. Check every boundary of the actual packet.
        for old in (0,1,2):
            possible = {old}
            for i in range(1,23):
                for start in (True,False):
                    occupancy = {n for m in possible for n in range(m+1)}
                    possible = {n for n in occupancy if n<=2} if start else {n+1 for n in occupancy}
                    time = i*640-(608 if start else 0)
                    arrived = i-int(start)
                    minimal = max(0,arrived-max(possible))
                    self.assertEqual(a.cutoff(time+1,22),(arrived,minimal))

    def test_admission_order(self):
        # State is (last admitted, last executed). Collapse visits without
        # changes. The second receive visit is after the tick on NotBusy.
        states = {(14,14)}
        seen = {}
        while states:
            accepted,executed = states.pop()
            for receive in (0,1):
                queued = accepted-executed
                if receive and queued==2:
                    continue
                new = accepted+receive
                if new>executed:
                    if new==17:
                        seen[bool(queued),False] = executed+1
                    else:
                        states.add((new,executed+1))
                elif accepted==16:
                    seen[False,True] = executed
                else:
                    states.add((accepted+1,executed))
        self.assertEqual(seen,{(False,False):17,(True,False):16,(False,True):16})
        self.assertEqual({k:a.dispatch(*k) for k in seen},seen)

    def test_missing_conditions(self):
        for deferred,full in product((False,True),repeat=2):
            self.assertEqual(a.dispatch(True,False,deferred=deferred,full=full),
                             15 if deferred or full else 16)
        self.assertRaises(ValueError,a.dispatch,True,True)
        self.assertRaises(ValueError,a.dispatch,False,0)

    def test_credit_to_read(self):
        for extra,count in ((0,19),(10,19),(18,7),(19,4),(20,2)):
            row = a.wire.chain(extra)[1]
            self.assertEqual(row['packet'],21)
            self.assertEqual(a.cutoff(row['start'],22)[1],count)

    def test_reject_modified(self):
        with patch.object(a.subprocess,'check_output',return_value=b'{}\n'):
            for name in a.PINS:
                self.assertRaises(ValueError,a.run_report,name,[])
        self.assertRaises(ValueError,a.run,None,None,None,[],None)

    def test_longer_prefix(self):
        rows = a.ranges()
        self.assertEqual((rows['noWaitByCount'],rows['through']),(34,50))
        self.assertEqual((rows['earlyMinimum'],rows['earlyMargin']),(6,1138))
        self.assertEqual((rows['atLeastFiveWithSpace'],rows['atLeastFourWithSpace']),(165,253))
        # Count actual reply lengths in each sliding host window rather
        # than summing a uniform estimate through the decimal boundary.
        messages = [b'ok\r\n'+a.wire.flow.ACK[15]]
        for n in range(16,270):
            messages.append(a.wire.flow.ACK[n])
            peak = len(b''.join(messages[-5:]))+18
            self.assertLessEqual(peak,rows['maximumWithNotice'])
            if n==104:
                self.assertEqual(peak,58)
                self.assertGreater(peak+18,63)
