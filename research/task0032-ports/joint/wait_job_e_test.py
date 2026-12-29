"""Credit timing, contiguous ledger gates and controls for the first X line."""
from itertools import product
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_job_e as e


class Credit(unittest.TestCase):
    def test_wire(self):
        for ack15,ack16 in ((62000,70000),(62000,130000),(150000,160000),(150000,200000)):
            data = e.host(ack15,ack16)
            self.assertEqual(data[4],(19,66320,80400))
            self.assertEqual(data[5][1],80400 if ack15==62000 else 150640)
            self.assertEqual(data[6][1]-data[5][2],max(0,ack16+640-data[5][2]))

    def test_counterfill(self):
        self.assertFalse(list(e.fillers(14,22)))
        self.assertEqual(list(e.fillers(13,22)),[(6,5,2,9603)])
        self.assertTrue(list(e.fillers(14,22,(262,2400,87))))
        self.assertTrue(list(e.fillers(14,2200)))

    def test_all_counts(self):
        for count in range(1,20):
            def valid(a,b,o):
                t = 22+262*a+1567*b+87*o
                if max((a-2)*2300,(b-3)*4096,(o-2)*16384)<=t:
                    return (a,b,o,t)
            cases = {valid(*v) for v in product(range(count+1),repeat=3) if sum(v)==count}
            self.assertEqual(set(e.fillers(count,22)),cases-{None})

    def test_separation(self):
        for bad in ((0,666),(True,666),(1402,640),(1402,662),(1402,666,26)):
            self.assertRaises(ValueError,e.horizon,*bad)
        self.assertGreater(e.horizon(1402,663)['hostGapMax'],0)

    def test_horizon(self):
        for edges in (198,199,1402):
            h = e.horizon(edges,666)
            self.assertEqual(h['anchor'],153)
            self.assertEqual(h['minimumEdges'],199)
            self.assertEqual(h['hostGapMax']>=0,edges>=199)
            self.assertEqual(h['hostGapMax']+1+30080,(edges-153)*666)
        self.assertEqual(e.horizon(1402,666)['hostGapMax'],801753)

    def test_changed_reaction(self):
        queue = e.job.binary.Stream.queue
        def delayed(host,earliest):
            queue(host,earliest+int(bool(host.acked)))
        with e.patch.object(e.job.binary.Stream,'queue',delayed):
            self.assertRaises(AssertionError,e.host,150000,160000)

    def test_price(self):
        def price(ins,q):
            return e.lower(ins,(0,),(q,))
        self.assertEqual(price({0:(2,'breq','.+0')},2),1)
        self.assertEqual(price({0:(2,'breq','.+4')},6),2)
        for width in (2,4):
            ins = {0:(2,'cpse','r1,r2'),2:(width,'nop','')}
            self.assertEqual(price(ins,2),1)
            self.assertEqual(price(ins,2+width),1+width//2)
            self.assertRaises(AssertionError,price,ins,8)


if __name__=='__main__':
    unittest.main()
