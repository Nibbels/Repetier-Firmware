"""Independent integer interpolation, progress and loop controls."""
from fractions import Fraction
from itertools import product
from random import Random
import unittest

from joint import wait_mesh_local as local


def evaluate(axis,values,x):
    if x<=axis[0]:
        return values[0]
    for i,(l,r) in enumerate(zip(axis,axis[1:])):
        if x<=r:
            return values[i]+int(Fraction((values[i+1]-values[i])*(x-l),r-l))
    return values[-1]


def exact(grid,x,y,z,f,s):
    relief = grid.relief
    rows = [evaluate(grid.x,tuple(-v for v in row),x) for row in grid.depths]
    h = evaluate(grid.y,rows,y)
    if z<0:
        h = 13
    elif z==0:
        h += 13
    elif z>=f+20*relief:
        h = 0
    elif z>f:
        h = int(Fraction(h*(f+20*relief-z),20*relief))
    fine = grid.reference+128*(grid.manual+s)
    return h+(1 if fine>=0 else -1)*((abs(fine)+50)//100)


def values(pair):
    return range(pair[0],pair[1]+1)


class Local(unittest.TestCase):
    def test_grid(self):
        grid = local.Profile((-3,0,4),(-1,1,3),((0,129,111),(240,0,650),(810,600,0)),-50,-2)
        for z in ((-2,5),(16,21),(16199,16206)):
            for x,y in (((-5,5),(-2,4)),((-2,2),(0,2)),((1,3),(1,3))):
                args = (x,y,z,(1,4),(1,3))
                lo,hi = local.targets(grid,*args)
                samples = [exact(grid,*p) for p in product(*(values(pair) for pair in args))]
                self.assertLessEqual(lo,min(samples))
                self.assertGreaterEqual(hi,max(samples))
        for x,y,z in product((-6,-3,-1,0,2,4,9),(-2,0,1,3,7),(-1,0,1,130,16201,16202)):
            s = exact(grid,x,y,z,2,25)
            self.assertEqual(local.targets(grid,(x,x),(y,y),(z,z),(2,2),(25,25)),(s,s))

    def test_opposed_slopes(self):
        grid = local.Profile((0,3),(0,2),((0,10),(10,0)))
        actual = [exact(grid,x,1,1,1,0) for x in range(4)]
        self.assertEqual(actual,[-5,-5,-5,-5])
        self.assertEqual(local.targets(grid,(0,3),(1,1),(1,1),live=(0,0)),(-6,-4))
        grid = local.Profile((0,12000),(0,12000),((0,810),(810,0)))
        self.assertEqual(local.targets(grid,(0,12000),(6000,6000),(1,1),live=(0,0)),(-406,-404))
        self.assertEqual(local.targets(grid,(0,12000),(6000,6000),(1,1)),(-406,-20))
        grid = local.Profile((local.MIN,local.MAX),(0,1),((0,65534),(65534,0)),3276600)
        self.assertEqual(local.targets(grid,(local.MIN,local.MAX),(-3,4),(1,1),live=(0,0)),(-32768,32766))

    def test_transfer(self):
        bands = [(a,b) for a in range(-3,4) for b in range(a,4)]
        for initial,goal,p in product(bands,bands,(0,1,2,5,local.SETTLED)):
            reached = set()
            for a,t in product(values(initial),values(goal)):
                d = abs(t-a)
                minimum = d if p==local.SETTLED else min(d,p)
                reached.update(a+((t>a)-(t<a))*r for r in range(minimum,d+1))
            result = local.path((goal,),initial,p)
            self.assertEqual(result['final'],(min(reached),max(reached)))
            self.assertEqual(result['peak'],max(abs(t-a) for t in values(goal)
                                               for a in (*values(initial),*values(goal))))

    def test_repeated_paths(self):
        rng = Random(2995)
        for _ in range(200):
            def pair():
                return tuple(sorted((rng.randint(-380,380),rng.randint(-380,380))))
            goals = tuple(pair() for _ in range(5))
            progress = tuple(rng.choice((0,1,73,230,local.SETTLED)) for _ in goals)
            initial = pair()
            loop = local.path(goals,initial,progress,True)
            many = local.path(goals*10,initial,progress*10)
            self.assertEqual(loop['peak'],many['peak'])
            self.assertEqual(loop['admitted'],many['admitted'])
            self.assertLessEqual(loop['start'][0],loop['final'][0])
            self.assertGreaterEqual(loop['start'][1],loop['final'][1])

    def test_thresholds(self):
        grid,patch,loop,edge = local.examples()
        self.assertEqual(local.minimum((patch,),patch,True),0)
        self.assertEqual(local.minimum(loop,loop[0],True),27)
        self.assertEqual(local.path(loop,loop[0],26,True)['firstOver'],20)
        self.assertEqual(local.path(loop,loop[0],27,True)['margin'],6)
        self.assertEqual(local.minimum(edge,(0,0)),6)
        self.assertEqual(local.path(edge,(0,0),5)['firstOver'],40)
        self.assertIsNone(local.minimum(edge,(0,0),True))
        self.assertIsNone(local.minimum(((-321,1),),(0,0)))
        self.assertEqual(local.minimum(((0,0),(320,320)),(-320,-320)),320)
        self.assertFalse(local.path(((0,0),),(321,321))['admitted'])  # sufficient test only

    def test_invalid(self):
        for args in (((0,0),(0,1),((0,0),(0,1))),((0,1),(0,1),((0,1),)),
                     ((0,1),(0,1),((1,1),(1,1))),((0,1),(0,1),((0,32769),(0,1)))):
            self.assertRaises(ValueError,local.Profile,*args)
        for args in (((),(0,0)),(((1,0),),(0,0)),(((0,0),),(False,0)),
                     (((local.MIN,local.MIN),),(0,0))):
            self.assertRaises(ValueError,local.path,*args)
        for p in (-1,True,(0,0),None,'idle'):
            self.assertRaises(ValueError,local.path,((0,0),),(0,0),p)
        profile = local.examples()[0]
        self.assertRaises(ValueError,local.targets,profile,(0,0),(0,0),(0,0),(0,10))
        self.assertRaises(ValueError,local.targets,profile,(0,0),(0,0),(0,0),(1,10),(0,301))


if __name__=='__main__':
    unittest.main()
