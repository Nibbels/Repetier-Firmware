import unittest
from parallel.d import wrap_window as budget


class Windows(unittest.TestCase):
    def test_explicit_carries(self):
        for b in range(1,4):
            for high, plain in ((1402, 690), (850,467)):
                maxima = []
                for prior in (False, True):
                    for publish in range(-1, b):
                        # -1 is the preceding B. If absent, no heavy event.
                        rest = sum(high if p==publish else plain for p in range(b))
                        if prior:
                            rest += max(0,(high if publish==-1 else plain)-436)
                        else:
                            rest += 111
                        maxima.append(rest)
                self.assertEqual(max(maxima), budget.carry_cost(b, high, plain))

    def test_open_budget(self):
        old = [i*i for i in range(24)]
        new = [100+(i//3)*10 for i in range(24)]
        for t in range(3,24):
            for end in range(1,t+1):
                expected = max(old[i]+new[j] for i in range(end+1)
                               for j in range(3,t+1) if i+j <= t)
                self.assertEqual(expected, budget.reserve(old, new, t, end))

    def test_further_pass_requires_new_analysis(self):
        with self.assertRaises(ValueError):
            budget.window(None, 4, 1402, 690)
