from unittest import TestCase
from unittest.mock import patch

from joint import wait_rxthermal20 as t


class Thermal(TestCase):
    def test_calendar(self):
        b,o = t.calendar()
        self.assertEqual((len(b),len(o)),(133,34))
        self.assertEqual(b[:7],[(27003,471770,339),(27004,475866,270),(27005,479962,270),
                               (27006,484058,339),(27007,488154,339),(27008,492250,493),
                               (27009,496346,379)])
        self.assertEqual(o[:2],[(7380,475802,80),(7381,492186,80)])
        self.assertEqual([x for x in b if x[2]>400],[(27008,492250,493),(27040,623322,495),
                         (27062,713434,404),(27072,754394,498),(27104,885466,495)])
        self.assertEqual(b[-1],(27135,1012442,339))
        self.assertEqual(o[-1],(7413,1016474,80))
        self.assertEqual([v for _,_,v in o],[80]*34)
        for group,grid in ((b,4096),(o,16384)):
            self.assertTrue(all(y[1]-x[1]==grid for x,y in zip(group,group[1:])))

    def test_window(self):
        self.assertEqual(t.calendar(471154,471769),([],[]))
        self.assertEqual(t.calendar(492186,492250),([(27008,492250,493)],[(7381,492186,80)]))
        self.assertEqual(t.calendar(492187,492249),([],[]))
        self.assertEqual(t.calendar(496346,496346),([(27009,496346,379)],[]))
        for a,b in ((t.BEGIN-1,t.END),(t.BEGIN,t.END+1),(t.END,t.BEGIN),(True,t.END),
                    (t.BEGIN,float(t.END))):
            self.assertRaises(ValueError,t.calendar,a,b)
        self.assertRaises(ValueError,t.calendar,hot_not_one=True)
        self.assertRaises(ValueError,t.calendar,bed_zero=1)
        self.assertRaises(ValueError,t.prior,b'WAIT_RXWAITING {}\n')

    def test_heaters(self):
        general,quiet,active = [dict((i,f) for i,_,f in t.calendar(bed_zero=z,hot_not_one=a)[0])
                                for z,a in ((False,False),(True,False),(True,True))]
        self.assertEqual({i for i in active if active[i]!=quiet[i]},{27009})
        self.assertEqual([v[27009] for v in (general,quiet,active)],[379,366,364])
        self.assertEqual([quiet[n] for n in (27003,27008,27062,27072,27105,27125)],
                         [336,491,401,495,273,335])
        self.assertEqual([general[n] for n in (27027,27066,27105,27125)],[345,345,276,338])

    def test_cuts(self):
        rows = {i:t.cuts(i) for i in range(t.FIRST,t.LAST+1)}
        for pc,expected in ((0xe012,[27027,27066,27105]),(0xdf24,[27009]),(0xdf6e,[27008]),
                            (0xdefa,[27062,27125]),(0xdf0c,[27062]),(0xdf0e,[27125]),
                            (0xe10c,[27072]),(0xe10a,[27008,27040,27104])):
            self.assertEqual([i for i,r in rows.items() if pc in r],expected)
        for n in (27002,27136,27003.0):
            self.assertRaises(ValueError,t.cuts,n)
        with patch.object(t.pub,'CHANNELS',(5,15,12)):
            self.assertRaises(AssertionError,t.cuts,27072)
        self.assertEqual(4096+153+72-t.B_MAX,1793)
        self.assertEqual(t.O_MAX,16383)
