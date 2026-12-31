from unittest import TestCase
from joint import solo_continuity as c


class Continuity(TestCase):
    def test_signed_rises_and_ties(self):
        x=c.coordinates([(10,-1),(20,1),(29,1)],5)
        self.assertEqual([x(t) for t in (9,10,19,20,29,30)],[5,4,4,5,6,6])
        for edges in ([(11,0)],[(9,1),(9,-1)],[(9,1),(8,1)]):
            with self.assertRaises(ValueError):
                c.coordinates(edges,0)

    def test_end_can_hide_an_error(self):
        a={237:780,238:784,239:793}
        self.assertEqual(c.differences(a,{237:780,238:785,239:793}),
                         dict(first=238,last=238,peak=1,different=1,end=0))
        self.assertEqual(c.differences(a,{237:780,238:785,239:794})['end'],-1)
        self.assertEqual(c.differences(a,a)['peak'],0)
        with self.assertRaises(ValueError):
            c.differences(a,{237:780,239:793})

    def test_fault_injection(self):
        edges=[(10,1),(12,-1),(31,1),(43,1)]
        self.assertEqual(c.controls(edges,{237:30,238:33,239:50},5,238),3)
        self.assertEqual(edges,[(10,1),(12,-1),(31,1),(43,1)])

    def test_independent_markers(self):
        for ms in (275,500):
            rows=[[i,1,0,0] for i in range(257+4*(ms==500))]
            tail=[6,12] if ms==275 else [0,4,5,6,7,13]
            for i,q in enumerate(tail,224):
                rows[i][1:3]=[q+1,q]
            cuts=c.marks(ms,rows)
            self.assertEqual(len(cuts),40)
            self.assertNotIn(264,cuts)
            self.assertEqual(cuts[265][0],cuts[263][0]+1)
            self.assertEqual(cuts[238][0]-cuts[237][0],1 if ms==275 else 5)
            rows[224][1:3]=[2,1]
            with self.assertRaises(ValueError):
                c.marks(ms,rows)
            with self.assertRaises(ValueError):
                c.marks(ms,rows[1:])
