"""Independent forward schedule for a different last occupied ACK."""
import unittest
from parallel.d import credit_shift as shift
from parallel.d.credit_x_test import previous_ends


class EarlyAck(unittest.TestCase):
    def test_change_anchor(self):
        for g in range(65,71):
            ack=2069
            paid=0
            while 640*(paid+1)<ack:
                paid+=1
                ack+=82
            self.assertEqual(paid,3)
            r=ack+42+(7+g)*640
            self.assertEqual(shift.limit(g),95*640-r)
        self.assertEqual(previous_ends(11083,6638+2*285),2)
        self.assertEqual(previous_ends(11083,6637+2*285),3)
        self.assertEqual(previous_ends(11083,6704),3)

    def test_published_pause(self):
        self.assertEqual(shift.pause(6199),(6529,16,640))
        self.assertEqual(shift.pause(6200),(6529,16,640))
        for work in (6529,6585,6638,6704,7208):
            last=shift.threshold(work)
            for p in (last,last+1):
                ends=[65280+p+j*640 for j in range(1,20)]
                self.assertEqual(previous_ends(ends[-1]-73399,work)<=2,p==last)
        with self.assertRaises(ValueError):
            shift.threshold(0)
        for p in (-1,8120,1.5):
            with self.assertRaises(ValueError):
                shift.pause(p)

    def test_early_controller(self):
        row=shift.observations()
        self.assertEqual(row['firstGap'],169)
        self.assertEqual([r[-1] for r in row['after']],[20560,22436,22775])
        for g in (64,71,65.5):
            with self.assertRaises(ValueError):
                shift.limit(g)
