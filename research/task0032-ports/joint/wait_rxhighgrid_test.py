from unittest import TestCase

from joint import wait_rxhighgrid as g


def cut():
    lease = g.lease
    at,through = lease.AT,g.old.END+g.t.B_MAX
    a,b = [lease.deadline(s,at,through,w) for s,w in zip(lease.prior.START,(10719,10731),strict=True)]
    return dict(at=at,through=through,last=[6841719,6852420],timer3=a,timer5=b,memory=lease.PIN)


class HighGrid(TestCase):
    def test_overlap(self):
        b,o = g.coverage()
        self.assertEqual((len(b),len(o)),(393,99))
        self.assertEqual(g.calendar(end=g.old.END),g.old.calendar(g.BEGIN))
        self.assertEqual([sum(c for _,_,c in seq) for seq in g.calendar(g.old.END+1)],
                         [122658,7855])
        self.assertEqual(g.calendar(8381146,8381146),([(28934,8381146,349)],[]))
        self.assertEqual(g.calendar(9183962,9183962),([(29130,9183962,336)],[]))
        self.assertEqual(g.END+1,9982682)

    def test_guard(self):
        sync = [7297562,28672,7310522]
        row = cut()
        until = g.END+g.t.B_MAX
        extended = g.extend(row,sync,until)
        self.assertEqual([extended[k]['left'][-1] for k in ('timer3','timer5')],[221,263])
        self.assertEqual(g.extend(row,sync,10040601)['timer3']['left'][-1],5)
        self.assertRaises(ValueError,g.extend,row,sync,10040602)
        self.assertRaises(ValueError,g.extend,row,sync[:2]+[7310523],until)
        self.assertRaises(ValueError,g.extend,row|dict(through=g.old.END),sync,until)
        row['timer5']['left'][-1] -= 1
        self.assertRaises(ValueError,g.extend,row,sync,until)

    def test_prologue(self):
        edges = {(p,):[(p+2,)] for p in range(0xde92,0xded8,2)}
        ops = {p:(2,'push') for p, in edges}
        for pc in (0xde96,0xde9c,0xded4,0xded6):
            ops[pc] = (2,'in')
        ops[0xde9a] = (2,'eor')
        def check(push=2):
            return g.prefix(edges,(0xde92,),ops,lambda op:push if op=='push' else 1)
        self.assertEqual(check(),65)
        self.assertRaises(ValueError,check,1)
        edges[(0xde94,)].append((0xde98,))
        self.assertRaises(ValueError,check)
        edges[(0xde94,)].pop()
        ops[0xdea0] = (2,'sei')
        self.assertRaises(ValueError,check)
        ops[0xdea0] = (2,'in')
        self.assertRaises(ValueError,check)

    def test_coincidences(self):
        self.assertEqual(g.calendar(8651418,8651482),([(29000,8651482,338)],[(7879,8651418,80)]))
        self.assertEqual(g.calendar(9675482,9675482),([(29250,9675482,413)],[]))
        self.assertEqual(g.calendar(9929370,9933530),([(29312,9929434,558),(29313,9933530,379)],
                                                      [(7957,9929370,80)]))
        self.assertEqual([i for i,f,j,c in g.pairs() if c>=580],[29152,29312])

    def test_packets(self):
        rows = g.windows()
        self.assertEqual([k for k,r in enumerate(rows,91) if r[0]>339],[94,97,98,102,106])
        self.assertEqual([k for k,r in enumerate(rows,91) if r[-1]>350],[93,94,98,102,106])
        self.assertEqual(rows[6],[345,29096,350])
        self.assertEqual(rows[-1],[558,29312,638])
        self.assertEqual(g.old.windows()[8],[496,28800,576])
        self.assertEqual(g.base.LAST,27760)

    def test_inputs(self):
        for start,end in ((g.BEGIN-1,g.END),(g.BEGIN,g.END+1),(g.END,g.BEGIN),(g.BEGIN,float(g.END))):
            self.assertRaises(ValueError,g.calendar,start,end)
        for name,pin in g.PINS.items():
            self.assertRaises(ValueError,g.post.prior.base.load,name,b'{}\n',pin)
