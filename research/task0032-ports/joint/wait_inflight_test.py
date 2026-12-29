"""X44 V2 stream. Boundaries of priority and credit."""
from unittest import TestCase

from joint import wait_inflight as w


class InFlight(TestCase):
    def test_priority(self):
        for d,p,s,limit in ((74,82,114,51),(84,66,102,63)):
            for offset in range(1,d+1):
                row=w.plan(d,offset)
                self.assertEqual((row['shift'],row['second']),(s,s+640))
                self.assertEqual(row['price'],p)
                self.assertEqual(row['rxFirst'],offset<=limit)
                self.assertEqual(row['rx'],165 if offset<=limit else 166+row['prior'])
                self.assertEqual(row['first'],166+p if offset<=limit else 165)
                self.assertLessEqual(s+offset,row['rx'])
            self.assertEqual(w.plan(d,limit)['shift']+limit,165)
            for x in (0,d+1):
                self.assertRaises(ValueError,w.plan,d,x)
        for d in (61,78):
            self.assertRaises(ValueError,w.plan,d,1)

    def test_received_order(self):
        for d in (74,84):
            for event_first in (True,False):
                loss=[x for x in range(1,d+1) if
                      w.overlap.classify(d+1269,x,event_first)=='dropped']
                self.assertEqual(loss,list(range(1,d-43+int(event_first))))
                self.assertTrue(all(w.plan(d,x)['rxFirst'] for x in loss))

    def test_five_slot_credit(self):
        for x in range(1,75):
            latest,gap=w.credit(x)
            self.assertEqual(latest+1280,114+x)
            self.assertEqual(gap,640-x)
            self.assertLess(latest,-526)
        self.assertEqual(w.credit(30),(-1136,610))
        self.assertEqual(w.credit(31),(-1135,609))

    def test_packet(self):
        body=w.PACKET[:-2]
        self.assertEqual(len(body),20)
        self.assertEqual(body[:8],bytes.fromhex('cd11000015000100'))
        self.assertEqual(w.PACKET[-2:],bytes((sum(body)%255,
                         sum((20-i)*x for i,x in enumerate(body))%255)))
