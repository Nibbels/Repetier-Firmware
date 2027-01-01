"""Arithmetic controls. The full graph recomputation reports its own curve digest."""
import unittest

from parallel.d import wrap_current as w


class CurrentTests(unittest.TestCase):
    def setUp(self):
        fg = [1202,1204,1207,1209,1211,1213,1215,1217,1219,1221,1223,1225,
              1229,1230,1234,1235,1237,1238,1240,1241,1448,1450,1453,1455]
        part = [1770,1782,1783,1785,1787,1909,1910,2021,2022,2023,2026]+[2027]*12+[2030]
        pre = [2,3,4,1383,1480,1481,1482,1485,1498,1500,2026]+[2027]*13
        end = [1378,1379,1380,1383,1384,1909,1910,2021,2022,2023,2026]+[2027]*13
        self.curves = (fg,part,pre,end)

    def test_graph_fixture(self):
        self.assertEqual(w.sha256(w.json.dumps(self.curves).encode()).hexdigest(),
                         '803c41e0fccc9293ac126b711ae44ae44829ff278db225fb90c127684646ae40')
        self.assertEqual(w.wide(self.curves,1402,690),(3946,3817,14473))

    def test_short_cut(self):
        self.curves[1][3] = 230+2086-2*236
        with self.assertRaises(AssertionError):
            w.wide(self.curves,1402,690)

    def test_compare_equality_fails(self):
        self.curves[0][9] += 4032-3946
        with self.assertRaisesRegex(ValueError,'OCR0B'):
            w.wide(self.curves,1402,690)

    def test_ack_equality_fails(self):
        self.curves[3][15] += 16384-14473
        with self.assertRaisesRegex(ValueError,'Overflow'):
            w.wide(self.curves,1402,690)

    def test_predecessor_repriced(self):
        regular = w.fixed(self.curves,1402,690)
        self.assertEqual(regular,dict(direct=3708,prior=2819,paid=436,
                                      wrapAck=10076,withAssumedWarmCosts=7982))
        self.curves[0][8] += 17
        changed = w.fixed(self.curves,1402,690)
        self.assertEqual(changed['paid'],436-17)
        self.assertEqual(changed['wrapAck'],10076+17)

    def test_thermal_margins(self):
        direct,prior,ack = w.wide(self.curves,1402,690)
        result = w.wrap.limits(1402,1321,95,ocr=max(direct,prior),ack=ack)
        self.assertEqual(result['timer3Low'],256+4096+direct-112+95)
        self.assertEqual(result['timer5Low'],256+128*4096+direct-112+1321)
        self.assertEqual(result['stampAge']+result['consumeMargin'],6250*256)


if __name__ == '__main__':
    unittest.main()
