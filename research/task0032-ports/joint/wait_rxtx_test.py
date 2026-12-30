import unittest
from unittest.mock import patch

from joint import wait_rxtx as proof


class Tx(unittest.TestCase):
    def test_seed(self):
        mem = bytearray(8704)
        mem[proof.p.WAIT] = 255
        mem[0x66a:0x66c] = bytes([24,24])
        mem[0x626:0x628] = bytes([4,4])
        pin = dict(at=0,memory='dummy')
        with patch.object(proof.queue.stop,'snapshot',return_value=pin):
            checked = proof.initial(mem)
            self.assertEqual(len(checked['zero']),15)
            for k in checked['zero']+[proof.p.WAIT]:
                mem[k] ^= 1
                self.assertRaises(ValueError,proof.initial,mem)
                mem[k] ^= 1
            mem[0x66b] ^= 1
            self.assertRaises(AssertionError,proof.initial,mem)

    def test_contexts(self):
        a,b = proof.PROBES
        rows = [((a,),1),((b,),1)]
        contexts = {7:dict(graph=rows)}
        self.assertEqual(proof.contexts_on(contexts),[1,1])
        rows.append(((b,),0))
        self.assertRaises(ValueError,proof.contexts_on,contexts)
        rows.clear()
        self.assertRaises(ValueError,proof.contexts_on,contexts)

    def test_window(self):
        t = proof.time(499,82)
        self.assertEqual(t['priorRx'],53)
        self.assertEqual(t['byteByWork']-t['window'],786)
        self.assertEqual(t['ms'],6)
        self.assertRaises(ValueError,proof.time,499,66)
        with patch.object(proof.block,'LIMIT',4000):
            self.assertRaises(AssertionError,proof.time,499,82)
