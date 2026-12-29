"""X44 #2995, boundaries for the local Timer1 interpreter examples."""
from types import SimpleNamespace
from unittest import TestCase

from joint import wait_example as w


class Example(TestCase):
    def test_pulse(self):
        for state,debt in ((0x8e,-399),(14,399)):
            row = dict(clock=-607,counter=696,sample=1101,state=state,remaining=debt,
                       pulse=True,fallback=False,restart=False)
            self.assertEqual(w.tail(row,84),14)
            for change in (dict(remaining=-debt,restart=True),dict(clock=1),
                           dict(fallback=True),dict(restart=True)):
                self.assertRaises(AssertionError,w.tail,row|change,84)

    def test_reversal(self):
        r = dict(clock=51017-935,counter=530,sample=935,state=1,remaining=-400,
                 pulse=False,fallback=True,restart=True)
        self.assertEqual(w.tail(r,84),15)
        self.assertRaises(AssertionError,w.tail,r|dict(fallback=False),84)
        r.update(clock=r['clock']-1)
        self.assertRaises(AssertionError,w.tail,r,84)
        self.assertEqual(w.tail(r|dict(fallback=False),84),15)

    def test_budget(self):
        row = dict(clock=4819-1817,counter=1817,sample=1817+84+625+4,state=128,
                   remaining=-16,pulse=False,fallback=False,restart=False)
        self.assertEqual(w.tail(row,84),0)
        self.assertRaises(AssertionError,w.tail,row|dict(sample=row['sample']+1),84)
        self.assertRaises(AssertionError,w.level,128,-15,1000)
        self.assertRaises(AssertionError,w.level,0,16,102034)

    def test_time_gap(self):
        cpu = SimpleNamespace(trace=[(0xec24,5),(w.CLI,90)],tx=84,cy=91)
        args = cpu,{},dict(cost=None,target=None),lambda *args:1
        w.verify_cost(*args)
        cpu.tx = 83
        self.assertRaises(AssertionError,w.verify_cost,*args)
        cpu.trace[1] = (w.CLI,89)
        self.assertRaises(AssertionError,w.verify_cost,*args)
