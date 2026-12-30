from hashlib import sha256
import unittest

from joint import wait_rxpostreview as r
from joint.wait_rxpostcut_test import first


class Recheck(unittest.TestCase):
    def test_chain(self):
        row = dict(packet=66,firstByte=5178333,**first())
        prior = [1122,5046748,5178333]
        packet = dict(first=5178333,last=5191773,byRun=[1279,1919,1919])
        self.assertEqual(r.check(66,prior,row,packet),(1144,5191773))
        for i in range(3):
            limits = packet['byRun'].copy()
            limits[i] += 1
            self.assertRaises(ValueError,r.check,66,prior,row,packet|dict(byRun=limits))
        for field in ('fifo','reads','packet','received','firstByte'):
            self.assertRaises(ValueError,r.check,66,prior,row|{field:row[field]+1},packet)
        self.assertRaises(ValueError,r.check,66,prior,row|dict(at=prior[1]+1919),packet)

    def test_reserve_is_not_maximum(self):
        data = bytearray(8736)
        row = dict(n=30)
        for word,message in ((9390,'active maximum'),(10142,'queue')):
            data[0x796:0x798] = word.to_bytes(2,'little')
            data[0x798] = 31
            row.update(memory=sha256(data).hexdigest(),queue=[5446,35,32,37])
            with self.assertRaisesRegex(ValueError,message):
                r.projection(row,data)
        data[-1] += 1
        self.assertRaises(ValueError,r.projection,row,data)
        self.assertRaises(ValueError,r.projection,row,data[:-32])
