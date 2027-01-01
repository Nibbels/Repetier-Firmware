"""Independent controls for regular warm short-service classes."""
import unittest
from parallel.d import pwm_short as b


class ShortTests(unittest.TestCase):
    def test_limit(self):
        self.assertEqual([b.price(b.KEY|b.SAMPLE,m) for m in range(3)],[339,336,333])
        self.assertEqual(b.price(b.KEY|b.SAMPLE|b.SCAN,2),339)
        self.assertEqual(b.price(b.PING|b.SAMPLE,2),332)
        self.assertEqual(b.price(b.SCAN|b.FEATURE|b.TEMP|b.SAMPLE,2),280)
        self.assertEqual(b.price(b.SCAN|b.FEATURE|b.TEMP|b.SAMPLE),286)
        self.assertEqual(b.price(b.KEY|b.SCAN|b.FEATURE|b.TEMP),326)

    def test_unavailable_paths(self):
        for event,miss in [(b.KEY|b.FRAME,0),(b.TEMP,0),(b.FRAME,1),(0,3)]:
            with self.assertRaises(ValueError):
                b.price(event,miss)
        with self.assertRaises(ValueError):
            b.by_index(0)

    def test_b_counter_origin(self):
        phase,compensate,period,scan,temp = 0,62,63,0,0
        for n in range(1,34000):
            event = b.SAMPLE
            if phase == 0:
                event |= b.FRAME
            phase = (phase+2)&255
            if phase & 4:
                event |= b.KEY
            compensate -= 1
            if not compensate:
                event |= b.PING
                compensate,period = period,125-period
            scan += 1
            temp += 1
            if scan == 39:
                event |= b.SCAN
                scan = 0
            if temp == 196:
                event |= b.FEATURE
            if temp == 391:
                event |= b.FEATURE|b.TEMP
                temp = 0
            self.assertEqual(b.by_index(n),b.price(event))
            self.assertEqual(b.by_index(n,sample=False),b.price(event)-29)


if __name__ == '__main__':
    unittest.main()
