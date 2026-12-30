from unittest import TestCase

from joint import wait_rxfastspan as f


CUT = dict(packet=71,step=1707,at=5882588,firstByte=5883644,fifo=0,reads=1300,received=1300)
ROW = dict(packet=71,startX=1708,first=5883644,last=5897084,cleared=5883285,stop=5901119,
           byRun=[1159,1417,1556])


class FastSpan(TestCase):
    def test_strict_boundaries(self):
        previous = CUT['at']-1920
        self.assertEqual(f.bind(71,previous,ROW,CUT),5897084)
        self.assertRaises(ValueError,f.bind,71,previous+1,ROW,CUT)
        for edit in (dict(cleared=5883644),dict(stop=5899003),dict(startX=1707),dict(last=5897083)):
            self.assertRaises(ValueError,f.bind,71,previous,ROW|edit,CUT)
        for edit in (dict(fifo=1),dict(received=1301),dict(reads=1299,received=1299),dict(packet=72)):
            self.assertRaises(ValueError,f.bind,71,previous,ROW,CUT|edit)

    def test_prices(self):
        exact = [1279,1919,1919]
        self.assertEqual(f.bind(71,5740950,ROW|dict(byRun=exact),CUT),5897084)
        for k in range(3):
            limits = exact.copy()
            limits[k] += 1
            self.assertRaises(ValueError,f.bind,71,5740950,ROW|dict(byRun=limits),CUT)

    def test_inputs(self):
        for key,pin in f.PINS.items():
            self.assertRaises(ValueError,f.prev.s.load,key,b'{}\n',pin)
