"""Adversarial times for the first changed dispatch."""
from unittest import TestCase
from parallel.d import before_more as more


class BeforeMore(TestCase):
    def test_all_possible_earlier_selections(self):
        for end in (-25, 239):
            row = more.changed(-131,end)
            for x in range(-131,end+1):
                for s in range(x,end+1):
                    self.assertLessEqual(s+33-x,row['age'])
                    self.assertGreaterEqual(x+640-(s+82),row['gap'])
            self.assertEqual(row['gap'],452 if end==-25 else 188)

    def test_strict_gap(self):
        # The first excluded service length permits completion exactly at RETI.
        self.assertEqual(more.changed(-131,239,price=269)['gap'],1)
        self.assertRaises(ValueError,more.changed,-131,239,price=270)
        self.assertRaises(ValueError,more.changed,-131,239,frame=452)
        self.assertRaises(ValueError,more.changed,240,239)

    def test_previous_wire(self):
        self.assertEqual(more.prefix(),dict(n57=-21786051,ack=-3088,gap=-3093))
        self.assertRaises(ValueError,more.check,b'{}\n')
