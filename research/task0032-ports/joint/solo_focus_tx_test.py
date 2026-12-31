from unittest import TestCase
from joint import solo_focus_tx as tx


def burst():
    return [
        [10,0x2a02e,tx.HEAD,0,63,63,152,9,5,7],
        [21,0x2a044,tx.CTRL,184,0,63,152,9,5,7],
        [60,0x29f40,tx.DATA,10,0,63,184,9,5,7],
        [64,0x29f48,tx.TAIL,0,0,63,184,9,5,7],
        [120,tx.REGULATE,tx.REGULATE,0,0,0,184,0,5,7],
        [160,0x29f1c,tx.CTRL,152,0,0,184,0,5,7],
        [230,tx.GRANT,tx.GRANT,0,0,0,152,0,5,7]]


def run(rows):
    return tx.trace(rows,0,63,b'\n',[(27,27,101),(122,122,183)])


class Transmit(TestCase):
    def test_wrap_and_shift(self):
        pub,ends,stops,ctrl,cli,peak=run(burst())
        self.assertEqual((pub,ends,stops),([(10,9,7)],[700],[183]))
        self.assertEqual((ctrl,cli,peak),([[120,0]],[[230,0,6,0,5]],1))

    def test_empty_still_enabled(self):
        rows=burst()
        rows[4][1:3]=[tx.GRANT,tx.GRANT]
        self.assertRaises(AssertionError,run,rows)

    def test_corruption(self):
        for i,j,v in ((0,3,63),(1,3,152),(2,0,15),(2,0,24),(2,1,0x29f48),
                      (2,3,11),(3,3,1),(4,5,63),(4,6,152),(5,3,184),(6,7,41)):
            rows=burst()
            rows[i][j]=v
            with self.subTest(event=i,field=j,value=v):
                self.assertRaises(AssertionError,run,rows)
