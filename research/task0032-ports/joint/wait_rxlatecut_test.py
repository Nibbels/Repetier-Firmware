from pathlib import Path
import sys
from unittest import TestCase

from joint import wait_rxlatecut as l, wait_rxpostcut_test as early


def busy():
    return dict(at=6011509,nextO=6013594,nextB=6013658,mask=0x207,ocrA=231,
                nextA=6012058,flags=0,counter0=223,
                compa=[[5986458,5986459,5986604],[6009498,6009500,6009731]])


def waiting():
    return dict(at=5882588,nextO=5882522,nextB=5882586,mask=0x205,ocrA=186,
                nextA=None,flags=7,counter0=1,
                compa=[[5859162,5859164,5859395],[5861722,5861728,5861873]])


class LateCut(TestCase):
    def test_masked_carry(self):
        row = waiting()
        l.timer(row,71)
        self.assertEqual(row['at']-row['nextO'],66)
        self.assertEqual(row['at']-row['nextB'],2)
        for key,value in dict(flags=5,nextA=5878106,mask=0x207,ocrA=187,counter0=0).items():
            self.assertRaises(ValueError,l.timer,row|{key:value},71)

    def test_active(self):
        row = busy()
        l.timer(row,72)
        self.assertEqual(row['nextA']-row['at'],549)
        for key,value in dict(flags=2,nextA=None,mask=0x205,ocrA=232,counter0=222).items():
            self.assertRaises(ValueError,l.timer,row|{key:value},72)
        row['compa'][-1][-1] += 1
        self.assertRaises(ValueError,l.timer,row,72)

    def test_cadence(self):
        states = [(6260,6297,2549),(7641,7671,2090),(9616,9640,1662)]+[(9390,9390,1704)]*3
        for packet,(old,new,delay) in enumerate(states,71):
            row = l.cadence(packet)
            self.assertEqual((row['completed'],row['rate'],row['delay']),(old,new,delay))
            self.assertLess((old+new)*(delay-1),32000000)
            self.assertGreaterEqual((old+new)*delay,32000000)
        for k in (70,77,True,72.0):
            self.assertRaises(ValueError,l.cadence,k)


if __name__=='__main__':
    report = l.p.fg.s.load('LATECUT',Path(sys.argv[2]).read_bytes(),
        'fd3bf9769d35975f4bd8a90d678ee57639019e92f2d26a8fd902106a13e647b7')
    early.traces(Path(sys.argv[1]),report['cuts'])
