from unittest import TestCase

from joint import solo_txturn as tx


class LastPublication(TestCase):
    def test_layer_boundaries(self):
        steps,tails = tx.geometry(tx.frames.host.MOVES)
        self.assertEqual(steps,[3622]+[80,79,79,79,79,80]*16)
        self.assertEqual([i for i,t in enumerate(tails) if t==4],list(range(15,198,13)))
        self.assertEqual(tails[-1],3)
        self.assertEqual([tails[i] for i in (38,87,137,186)],[1,0,2,0])
        self.assertEqual([tails[i] for i in (42,92,142,192)],[0,3,1,0])
        self.assertEqual([tails[i] for i in (41,91,141,191)],[4,2,0,0])

    def test_fifo(self):
        # Relax the timing and repeat checks. Lowercase stands for two
        # movements in one slot. Keep only the last nine slots since any
        # earlier ones can only postpone service of this suffix.
        moves = tx.frames.host.MOVES
        _,tails = tx.geometry(moves)
        states = {''}
        for i,(axis,_,_) in enumerate(moves,1):
            added = {'WWWW'+axis}
            for q in states:
                added.add((q+axis)[-9:])
                if len(q)>=3 and axis!='Z' and q.endswith(axis):
                    added.add(q[:-1]+axis.lower())
            states = {q[j:] for q in added for j in range(len(q)+1)}
            for q in states:
                # Discard the front even if the second half of a repeat could help.
                if 'X' not in q[1:].upper():
                    self.assertLess(len(q),tx.needed(tails[i],q.count('W')))
                    self.assertLess(len(q),tx.needed(tails[i]))
            if i==41:
                self.assertTrue({'XYYYZ','WWWWYYYZ','xYYYZ','XYyZ'}<=states)

    def test_depth(self):
        self.assertEqual([tx.needed(4,w) for w in range(5)],[6,6,7,8,9])
        self.assertEqual((tx.needed(),tx.needed(0),tx.needed(0,0)),(9,5,2))
        for bad in (-1,5,True,0.5):
            self.assertRaises(ValueError,tx.needed,bad)
            self.assertRaises(ValueError,tx.needed,0,bad)
