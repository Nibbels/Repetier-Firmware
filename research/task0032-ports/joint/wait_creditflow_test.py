from itertools import product
from unittest import TestCase
from unittest.mock import patch

from joint import wait_creditflow as c


class Host(TestCase):
    def test_exact_credit(self):
        base = c.host({})
        for ack in (15,16,17,18,98,99,100,266,267,268):
            late = c.host({ack:200000})
            self.assertEqual(base[ack+4],late[ack+4])
            self.assertGreater(late[ack+5][0],base[ack+5][0])
        self.assertEqual(c.host({269:200000}),base)

    def test_reaction(self):
        queue = c.job.binary.Stream.queue
        def longer(h,earliest):
            queue(h,earliest+(len(h.acked)==3))
        with patch.object(c.job.binary.Stream,'queue',longer):
            self.assertRaises(AssertionError,c.host,{17:200000})

    def test_partial(self):
        for margin,extra in ((0,0),(640,0),(641,1),(1280,1),(1281,2)):
            row = dict(packets=[(21,10000),(22,margin-c.CLOCK[22])])
            self.assertEqual(c.cut(row)['extra'],extra)
        self.assertEqual(c.follow(dict(packets=[(22,14080)]))['complete'],22)
        self.assertEqual(c.follow(dict(packets=[(22,14081)]))['complete'],23)
        self.assertRaises(ValueError,c.follow,dict(packets=[(22,0)]))


class Windows(TestCase):
    def test_stationary(self):
        self.assertEqual(c.remaining(30,0,False),29*1570)
        self.assertEqual(c.remaining(30,0,True),28*1570+47338)
        self.assertEqual(c.remaining(30,29,True),47338-22)
        self.assertEqual(c.remaining(30,29,False),1570-22)
        for w in (-1,True,30):
            self.assertRaises(ValueError,c.remaining,30,w,True)

    def test_first_unfinished(self):
        enough = c.flow(17,30,28,True)
        self.assertEqual(enough['credits'],[(15,14,15),(16,21,22),(17,28,29)])
        self.assertEqual(c.prefix(enough),list(range(18,23)))
        self.assertEqual(c.prefix(c.flow(17,30,29,True)),list(range(18,22)))
        self.assertEqual(c.follow(enough)['bytes'],10)
        self.assertEqual(c.cut(enough)['nextOffset'],244)
        self.assertEqual(c.cut(c.flow(17,30,18,False))['nextOffset'],205)
        self.assertEqual(c.cut(c.flow(17,30,18,False,17378))['nextOffset'],232)

    def test_expanded_max(self):
        # Expand the host recurrence in wall clocks, relative to last X.
        for (n,edges),standing,m in product(c.geometry().items(),(False,True),(8,18,28,29,63)):
            row = c.flow(n,edges,m,standing)
            for k,margin in row['packets']:
                def work(start):
                    return sum(len(c.PACKETS[j])*640 for j in range(start,k+1))
                ends = [work(n+1)-row['initial']]
                for j in range(max(n+1,20),k+1):
                    old = m-sum(len(c.ACK[i]) for i in range(j-4,n+1))
                    left = row['initial'] if old<=0 else c.remaining(edges,old+1,standing)
                    ends.append(1920+work(j)-left)
                self.assertEqual(-margin,max(ends))

    def test_tail_and_decimal_width(self):
        self.assertEqual(c.flow(100,30,18,True)['credits'][-2][1],10)
        self.assertEqual(c.flow(99,30,18,True)['credits'][-2][1],11)
        for n in (268,269,270):
            row = c.flow(n,30,28,True)
            self.assertEqual(c.prefix(row),list(range(n+1,274)))
            self.assertEqual(c.cut(row)['nextOffset'],68+256*22+34)

    def test_limits(self):
        for args in ((14,30,7),(271,30,8),(100,30,7),(17,30,64),(17,True,8)):
            self.assertRaises(ValueError,c.flow,*args,False)
        self.assertEqual(c.compare()['worstStanding'],(18978,19))
