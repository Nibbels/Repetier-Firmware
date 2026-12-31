from unittest import TestCase

from joint import solo_contour_e as e


def fixture():
    # 840 nominal steps plus one ECMP step on the second booking.
    # Retain two steps of advance, with one still pending at each corner.
    book=[[10,e.BASE,e.UNIT//2,0],[20,e.BASE,e.UNIT//2,e.UNIT//2],[21,e.EXTRA,e.UNIT//2,e.UNIT]]
    book.extend([10*i,e.BASE,0,0] for i in range(3,841))
    edges=[[t+2,1,True,0] for t,*_ in book]+[[4,1,True,0],[8410,-1,True,0]]
    corners=[]
    for j in range(1,65):
        # Independent 13,13,13,14,13,13,13,13 pattern.
        n=13*j+(j+4)//8
        corners.append([10*n+6,0,0,0,0,n+2,1,2])
    return dict(book=book,extruder=sorted(edges),retired=corners,finalE=841,
                checkpoints=[[0,8500,0,0,0,841],[]]),corners


class ContourExtruder(TestCase):
    def test_rounding_and_release(self):
        self.assertEqual([e.demand(4*i) for i in range(1,17)],
                         [53,105,158,210,263,315,368,420,473,525,578,630,683,735,788,840])
        self.assertEqual(e.check(*fixture()),dict(corners=64,base=840,extra=1,net=841,
                                                 local=[1,1],maxLocal=1,lastCorner=1,endDifference=0))

    def test_correct_end_hides_late_booking(self):
        d,c=fixture()
        d['book'][13][0]=137
        with self.assertRaisesRegex(ValueError,'nominal E'):
            e.check(d,c)

    def test_correct_end_hides_late_motor_pulse(self):
        d,c=fixture()
        d['extruder'][14][0]=137
        with self.assertRaisesRegex(ValueError,'balance'):
            e.check(d,c)

    def test_pending_and_lead(self):
        for i in (5,6,7):
            d,c=fixture()
            c[17][i]+=1
            with self.assertRaisesRegex(ValueError,'balance'):
                e.check(d,c)

    def test_no_spurious_or_missing_extra(self):
        rows=fixture()[0]['book']
        for bad in (rows[:2],rows[2:],rows[:3]+[[24,e.EXTRA,0,0]],rows[:1]+rows[2:]):
            with self.assertRaises(ValueError):
                e.bookings(bad)

    def test_all_corners_and_settled_end_required(self):
        d,c=fixture()
        for bad in (c[:-1],c[::-1],c[:17]+[c[16]]+c[18:]):
            with self.assertRaises(ValueError):
                e.check(d,bad)
        d['extruder'][-1][0]=8500
        with self.assertRaisesRegex(ValueError,'settled'):
            e.check(d,c)
