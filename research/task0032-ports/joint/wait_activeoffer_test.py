from itertools import product
from unittest import TestCase

from joint import wait_activeoffer as offer


class ActiveOffer(TestCase):
    def test_arbitration(self):
        for t,flag,vector in product(range(-640,641),(0,32),(0,21,22,23,25,26)):
            winner = vector if vector in (21,22,23,25) else 26 if t<=0 else 0
            if (t>0 and flag) or winner!=vector:
                self.assertRaises(ValueError,offer.choice,t,flag,vector)
            else:
                result = offer.choice(t,flag,vector)
                self.assertEqual(result=='tx',vector==26)
                self.assertEqual(result=='busy',vector==0)

    def test_refresh(self):
        self.assertEqual(offer.choice(0,0,26),'tx')
        self.assertEqual(offer.choice(-1,0,26),'tx')
        self.assertEqual(offer.choice(1,0,0),'busy')
        self.assertRaises(ValueError,offer.choice,True,32,26)
        self.assertRaises(ValueError,offer.choice,0,32,17)

    def test_five_credit_replay(self):
        # Five equal packets, followed by a response on an independent
        # clock and then a packet that has caught up with its predecessor.
        lengths = [2]*6+[5666-12]
        origin = 100
        packets,reads = [],[]
        for n,length in enumerate(lengths,15):
            if n==20:
                origin += 7
            end = origin+640*length
            packets.append((n,origin,end))
            reads.extend((t,t+33) for t in range(origin+640,end+1,640))
            origin = end
        a = packets[5][1]-640
        d = dict(ms=0,packets=packets,reads=reads,acknowledgements=[(15,a),(16,a+640)])
        events = offer.phase.packets(d)
        self.assertEqual(events[packets[4][-1]][2],15)
        self.assertEqual(events[packets[-1][-1]][2],20)
        c = packets[5][1]+640-35
        check = offer.phase.compare(d,[(c-640,c),(c-42,c+640)])
        self.assertEqual(check['hits'],[(20,1,20,35,c)])
        self.assertEqual(offer.phase.compare(d,[(c-640,c),(c,c+640)])['hits'],[])
        d['acknowledgements'][0] = (15,a-1)
        self.assertRaises(AssertionError,offer.phase.packets,d)
