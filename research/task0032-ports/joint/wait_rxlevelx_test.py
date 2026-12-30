import unittest

from joint import wait_rxlevelx as x


class FractionalAdvance(unittest.TestCase):
    def test_schedule(self):
        for k in (1830,1901,1993):
            prefix = 'cap' if k==1830 else 'level'
            self.assertEqual([x.name(k,d) for d in (0,1,2,255)],
                             [prefix+q for q in ('Old','Old','New','New')])
        self.assertEqual(x.name(1951,0),'join')
        for k,d in ((1838,0),(1900,-1),(1997,2),(1901,256),(1951,False)):
            self.assertRaises(ValueError,x.name,k,d)

    def test_acceleration(self):
        row = dict(n=30,step=1829,packet=73,lead=22,pending=0,phase=0,remaining=31,
                   rate=9640,energy=92936965,delay=1662)
        result = x.trajectory(row)
        self.assertEqual(result['period'],list(range(1658,1629,-4)))
        self.assertEqual(result['booked'],[1830])
        for key in ('lead','pending','rate','energy','delay','phase','remaining','step'):
            self.assertRaises(ValueError,x.trajectory,row|{key:row[key]+1})

    def test_level_join(self):
        row = dict(n=33,step=1944,packet=75,lead=22,pending=0,phase=28,remaining=7,
                   rate=9390,energy=88172100,delay=1704)
        result = x.trajectory(row)
        self.assertEqual(result['period'],[1704]*7)
        self.assertEqual(result['booked'],[])
        self.assertEqual(result['stop'],1952)
