from itertools import product
from random import Random
from unittest import TestCase

from joint import wait_readyline as r


def brute(points,releases,k,step):
    """Allocate competing services in all ways. Use actual wall time."""
    choices = [[-1]*(k+1) for _ in range(len(releases)+1)]
    def walk(i,used,last,removed,ready):
        if i==len(choices):
            return
        pub = releases[min(i,len(releases)-1)]
        eligible = [u for u in points if u>last and u>pub and u+removed>ready]
        # A single exhausted schedule defeats the guarantee for its
        # budget, even if another allocation still completes the byte.
        for b in range(used+len(eligible),k+1):
            for row in choices[i:]:
                row[b] = float('inf')
        for steals,t in enumerate(eligible[:k-used+1]):
            budget = used+steals
            for b in range(budget,k+1):
                choices[i][b] = max(choices[i][b],t)
            write = t+removed+42
            due = max(write,ready+640) if step==566 else write+640
            walk(i+1,budget,t,removed+74,due)
    walk(0,0,0,0,0)
    return choices


class Status(TestCase):
    def test_explicit_allocations(self):
        random = Random(32017)
        for step in (566,608):
            for _ in range(40):
                pubs = sorted(random.sample(range(1,2700),4))
                points = sorted(random.sample(range(1,5200),42))
                expected = brute(points,pubs,5,step)
                actual = r.envelope(points,pubs,5,step)
                for i,row in enumerate(actual):
                    self.assertEqual(row,expected[i][:len(row)])
                    if len(row)<6:
                        self.assertEqual(expected[i][len(row)],float('inf'))
                if len(actual)<len(expected):
                    self.assertFalse(actual[-1])

    def test_equal_edges(self):
        # The second selection must wait past readiness at +566.
        self.assertEqual(r.envelope([1,2,566,567,570],[1],0),[[2],[567]])
        self.assertEqual(r.envelope([1,2,610,611],[1],0,608),[[2],[611]])
        self.assertEqual(r.envelope([1,2,3],[1],2),[[2,3],[]])

    def test_more_ticks_do_not_create_more_unserved_bytes(self):
        for step in (566,608):
            for delay,cut in product((1,250,689),(100,400,850,1320)):
                points = list(range(3,2600,11))
                pubs = [13,37,81]
                transform = lambda t:t+delay*(t>cut)
                old = r.envelope(points,pubs,12,step)
                new = r.envelope(list(map(transform,points)),list(map(transform,pubs)),12,step)
                self.assertEqual(len(old),len(new))
                for u,v in zip(old,new,strict=True):
                    self.assertTrue(all(b<=transform(a) for a,b in zip(u,v,strict=True)))

    def test_failure_at_cut(self):
        self.assertEqual(r.envelope([1,2,3,601,602,603],[1],3),[[2,3,601,602],[601,602,603]])
        self.assertEqual(r.envelope([1,2,3,601,602,603],[1],3,608),[[2,3,601,602],[]])

    def test_invalid(self):
        for points,release,k,step in (([],[1],1,566),([1,2],[],1,566),([2,2],[1],1,566),
                ([1],[2,1],1,566),([1],[1],-1,566),([1],[1],True,566),([1],[1],0,640)):
            self.assertRaises(ValueError,r.envelope,points,release,k,step)
