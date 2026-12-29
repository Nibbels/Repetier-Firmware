from itertools import product
from unittest import TestCase
from unittest.mock import patch

from joint import wait_backlog as b


class Backlog(TestCase):
    def test_strict_bound(self):
        for n in range(17,270):
            for count in range(1,min(5,273-n)+1):
                for depth in (1,8,26,63):
                    row = b.backlog(n,count,depth=depth)
                    # Walk individual remaining bytes starting when the last
                    # LF hits UDR, allowing two frames and the host reaction.
                    elapsed = 3*640
                    for i in range(n+1,n+1+count):
                        for _ in b.w.flow.PACKETS[i]:
                            elapsed += 640
                    self.assertEqual(row['clocks'],elapsed)
                    work = (row['edge']-depth-1)*666-22
                    self.assertGreater(work,elapsed)
                    self.assertLessEqual(work-666,elapsed)
                    self.assertEqual(row['margin'],work-elapsed)
                    self.assertGreaterEqual(row['retained'],30)

    def test_untouched_lines(self):
        # Even grant four warmups and a partially executed line together.
        for n,warm,partial in product((51,266,267,268,269),range(5),range(2)):
            row = b.backlog(n,min(5,273-n))
            q = row['minimumSlots']
            for start in (q,40):
                left = start-warm-partial
                self.assertGreaterEqual(30*left,row['edge'])
                self.assertGreaterEqual(left-(row['edge']-1)//30,start-row['removed'])
            self.assertLess(30*(q-1-5),row['edge'])

    def test_fifo_debit(self):
        # Any number of bytes of the interval can already have been
        # transferred to hardware. If UDR still holds one, it was among them.
        for row in b.w.chain(18)[1:]:
            depth = row['depth']
            windows = b.stronger(row)['window']
            for taken in range(depth+1):
                for held in range(min(taken,1)+1):
                    writes = max(0,windows-held)
                    self.assertGreaterEqual(taken+writes,depth)
            # An unrelated old UDR would consume one window even when
            # none of these bytes has been taken yet.
            self.assertLess(windows-1,depth)
            self.assertGreaterEqual(row['window']-1,depth)

    def test_all_credits(self):
        old = b.w.chain(18)
        for before,row in zip(old[:-1],old[1:],strict=True):
            self.assertGreater(before['start'],0)
            improved = b.stronger(row)
            self.assertEqual(improved['window']+1,row['window'])
            self.assertEqual(improved['start'],row['start']+1570)
            self.assertGreaterEqual(improved['complete'],6)
            self.assertGreaterEqual(improved['cleanReads'],4)
        self.assertRaises(ValueError,b.stronger,old[0])
        self.assertRaises(ValueError,b.stronger,dict(old[1],window=25))

    def test_thresholds(self):
        data = b.proof()
        self.assertEqual(data['first']['start']-5*640,4278)
        self.assertEqual(data['minimumStart']-6*640,498)
        self.assertEqual((data['four']['edge'],data['five']['edge']),(152,173))
        self.assertEqual((data['four']['margin'],data['five']['margin']),(346,252))
        self.assertEqual(data['last']['clocks'],(3+22+10+10+14)*640)

    def test_inputs(self):
        for n,k,depth in ((16,4,63),(270,3,7),(269,5,8),(18,6,40),(51,0,9),
                          (50,4,0),(50,4,64),(51,True,9),(51,4,False)):
            self.assertRaises(ValueError,b.backlog,n,k,depth=depth)
        with patch.object(b.arrival,'run',return_value={}):
            self.assertRaises(ValueError,b.run,None,None,None,[],None)
