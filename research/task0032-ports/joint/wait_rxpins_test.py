import unittest
from unittest.mock import patch

from joint import wait_rxpins as pins


class Choices(unittest.TestCase):
    def setUp(self):
        self.paths = [format(i,'012b') for i in range(4096)]

    def test_short_and_long(self):
        p = self.paths.pop()
        self.paths += [p+'0',p+'10',p+'11']
        pins.validate(self.paths)
        self.paths.pop()
        self.assertRaises(ValueError,pins.validate,self.paths)

    def test_duplicate_or_parent(self):
        self.assertRaises(ValueError,pins.validate,self.paths+[self.paths[-1]+'1'])
        self.paths[3] = self.paths[2]
        self.assertRaises(ValueError,pins.validate,self.paths)
        self.paths[3] = '2'*12
        self.assertRaises(ValueError,pins.validate,self.paths)
        self.assertRaises(ValueError,pins.validate,[])

    def test_leaf_checks(self):
        # Even a complete prefix code cannot replace the expected cuts.
        rows = [(p,(0,0,0) if p[11]=='1' else None,(33,)*64) for p in self.paths]
        self.assertRaises(AssertionError,pins.summary,rows)
        rows[0] = (self.paths[0],None,(33,)*63+(1280,))
        self.assertRaises(AssertionError,pins.summary,rows)

    def test_both_pin_values(self):
        for pc,addr in pins.SAMPLE.items():
            for bit in (0,1):
                u = object.__new__(pins.Pins)
                u.z_started,u.z_choice,u.pc,u.irq = True,bit,pc+4,[(17,1)]
                with patch.object(pins.x.win.Decisions,'read',return_value=0x9d):
                    self.assertEqual(u.read(addr),0x9d|bit<<1)
                    self.assertEqual(u.z_prefix,str(bit))
                    self.assertIsNone(u.z_choice)

    def test_workers(self):
        for jobs in (0,True,33):
            self.assertRaises(ValueError,pins.run,*([None]*7),jobs)
