"""X44 #2995, boundaries of the PWM event partition."""
import unittest

from joint import pwmprice as pwm


class Prices(unittest.TestCase):
    def test_combinations(self):
        for bits in range(512):
            high0,low0,high1,low1,a,b,c,old,valid = (bits>>i&1 for i in range(9))
            ok = high0+low0<=1 and high1+low1<=1 and not c and a+b<=1 and old+valid<=1
            self.assertEqual(pwm.compatible(bits),ok)
        for pc in (0xd202,0xd212,0xd222):
            self.assertFalse(pwm.compatible(pwm.EVENTS[pc]|pwm.EVENTS[0xd1ee]))

    def test_paths(self):
        # The longest apparent path contains a contradictory pair. Neither
        # its prefix nor a path cut at a deleted instruction may reach RETI.
        for x,y in ((0xdf4e,0xdf6a),(0xdf5c,0xdf7c),(0xd20a,0xd21a),
                    (0xd222,0xd1ee),(0xd22a,0xd22a)):
            rows = [(0,[(1,100),(3,3),(4,9),(5,1000)]),
                    (x,[(2,80)]),(y,[(6,1)]),(0xdf3a,[(6,2)]),
                    (0xe14a,[(6,4)]),(None,[]),(0,[])]
            rows[0][1].append((6,1))
            self.assertEqual(pwm.tables(rows,10,5),((16,20,28,28),)*3)
            self.assertEqual(pwm.independent(rows,10,5),pwm.tables(rows,10,5))
            self.assertEqual(pwm.tables(rows,10,5,test=None)[0][0],196)

    def test_sync_and_cut(self):
        # Retry, sync and an active-channel test have separate conditions.
        rows = [(0,[(1,20),(2,30),(3,40),(4,50),(5,5),(6,2),(7,1)]),
                (0xde56,[(7,1)]),(0xde68,[(7,1)]),(0xdbda,[(7,1)]),
                (0xde56,[(8,1)]),(0xdf3a,[(7,1)]),(0xe14a,[(7,1)]),
                (0,[]),(0xde74,[(9,1)]),(0,[])]
        self.assertEqual(pwm.tables(rows,10,5),((56,56,18,18),(56,56,18,18),(46,46,18,18)))
        rows[0][1].remove((3,40))
        self.assertEqual(pwm.tables(rows,10,5)[1],(16,21,18,18))

    def test_dispatch_once(self):
        self.assertEqual([pwm.tighten(row) for row in pwm.timer.B],
                         [(728,837,797,797),(582,691,651,651),(654,738,723,723)])
        with self.assertRaises(ValueError):
            pwm.tighten(pwm.B[0])
        class Clock:
            def timelines(self,*_):
                yield (737,848,806,806),(4,)*7,(1,1),2,231,85
        self.assertEqual(list(pwm.Proof(Clock()).timelines(None,None,None)),
                         [((728,837,797,797),(4,)*7,(1,1),2,231,85)])


if __name__=='__main__':
    unittest.main()
