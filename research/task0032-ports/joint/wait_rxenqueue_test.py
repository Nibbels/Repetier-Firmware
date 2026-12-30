import unittest
from unittest.mock import patch

from joint import wait_rxenqueue as proof


class Enqueue(unittest.TestCase):
    def bound(self,i,rx=82):
        return proof.floor(i,2648+15271,499,232,rx)

    def test_strict_witnesses(self):
        for i in range(64):
            through = 640*i+1279
            rounds = self.bound(i)
            prior = 17280+2648+15271
            for timers,b,rx,later in rounds:
                self.assertLessEqual(rx,i-27)
                self.assertLess(640*(26+rx)+1279+49,prior)
                self.assertEqual(later,35199+499*timers+232*b+82*rx)
                prior = later
            self.assertGreater(prior,through)

    def test_last(self):
        self.assertEqual(self.bound(52),[])
        self.assertEqual(self.bound(53),[[5,4,26,40754]])
        self.assertEqual(self.bound(63),[[5,4,26,40754],[5,5,35,41724]])
        self.assertRaises(ValueError,self.bound,63,0)
        for k in (-1,True,64):
            self.assertRaises(ValueError,self.bound,k)

    def test_snapshot(self):
        mem = bytearray(8704)
        for k,v in proof.memory().items():
            mem[k] = v
        with patch.object(proof.stop,'snapshot',return_value={}):
            self.assertEqual(proof.check(mem,proof.SP)['plannerBytes'],196)
            self.assertRaises(ValueError,proof.check,mem,proof.SP+1)
            for k in proof.memory():
                mem[k] ^= 1
                self.assertRaises(ValueError,proof.check,mem,proof.SP)
                mem[k] ^= 1

    def test_saved_registers(self):
        class CPU:
            at = 0x1234
            op,args,sp,saved = 'push',('r6',),0x2100,{}
        cpu = CPU()
        regs = proof.Registers(cpu,0x3456)
        self.assertEqual(regs[24:26],b'\x56\x34')
        regs[6]
        self.assertEqual(cpu.saved,{0x2100:6})
        cpu.op = 'pop'
        regs[6] = 0
        cpu.op = 'mov'
        self.assertRaises(AssertionError,regs.__getitem__,6)
        regs[6] = 3
        self.assertEqual(regs[6],3)
