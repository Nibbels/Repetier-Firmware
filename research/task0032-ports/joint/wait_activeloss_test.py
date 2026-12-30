from unittest import TestCase
from joint import wait_activeloss as loss


class Loss(TestCase):
    def test_turn_and_full(self):
        for start in range(256):
            pos = start
            for i in range(255):
                pos,bits = loss.accept(pos,start,0,0xe3)
                self.assertEqual((pos,bits),((start+i+1)%256,0))
            self.assertEqual(loss.accept(pos,start,0,0),(pos,1))
            self.assertEqual(loss.accept(pos,(start+1)%256,0,0),(start,0))

    def test_flag_priority(self):
        for state in (0x80,0x81,1,4,8,16,28,29):
            for status in (0,1,4,8,16,28,128,255):
                for tail in (0,1,255):
                    self.assertEqual(loss.accept(0,tail,state,status),(0,state|(28&status)))
        for flag in (4,8,16):
            self.assertEqual(loss.accept(255,0,0,flag),(255,flag))
        self.assertRaises(ValueError,loss.accept,256,1,0,0)
        self.assertRaises(ValueError,loss.accept,0,0,False,0)

    def test_all_prefixes(self):
        pre,packets = loss.profile()
        offsets = [len(pre)]
        for p in packets:
            offsets.append(offsets[-1]+len(p))
        self.assertEqual(offsets[-1],5734)
        for k in (1,5,11,12):
            values = [offsets[sent]-offsets[done] for sent in range(260)
                      for done in range(sent+1) if sent-done<=k]
            self.assertEqual(max(values),22*k)
            self.assertEqual(max(values),loss.credit(list(map(len,packets)),k))
        self.assertGreater(max(values),255)
        self.assertEqual(loss.credit([10,14,22,22,20],2),44)
        for sizes,window in (([],1),([0],1),([True],1),([1],0),([1],True)):
            self.assertRaises(ValueError,loss.credit,sizes,window)
