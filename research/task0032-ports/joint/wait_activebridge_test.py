"""Tail calls, balanced restores and windows crossing either return."""
from unittest import TestCase
from unittest.mock import patch

from joint import wait_activebridge as b


class Bridge(TestCase):
    def test_return(self):
        # A RET to 40 calls a helper. That helper tail-jumps to RET 80.
        g = {0x711e:set(),40:{44},44:set(),60:{80},80:set()}
        ins = {p:(2,name,'') for p,name in zip(g,('ret','call','ret','jmp','ret'),strict=True)}
        with patch.object(b,'CALLS',{36}):
            rows,_ = b.destinations(g,{40:60},ins,{})
        self.assertEqual(rows,{36:{(44,())},b.TAIL:{(0x711e,())}})

    def test_restore(self):
        cli,out = 0x22262,0x22270
        g = {0x711e:{cli},cli:{out},out:{0x22274},0x22274:set()}
        ins = {p:(2,name,'') for p,name in zip(g,('in','cli','out','ret'),strict=True)}
        with patch.object(b,'CALLS',set()):
            self.assertEqual(b.destinations(g,{},ins,{})[0][b.TAIL],{(0x22274,(cli,))})
            for bad in (cli,out):
                self.assertRaises(AssertionError,b.destinations,g,{},ins|{bad:(2,'nop','')},{})

    def test_windows(self):
        # The previous mask leaves at least six ordinary intervals.
        # Allow both panel locks even with nothing between them.
        for first in (36,119):
            for later in ([],[20,38]):
                costs = [first]+6*[5]+later
                for n in range(1,8):
                    for i in range(len(costs)-n+1):
                        self.assertLessEqual(sum(costs[i:i+n]),5*n+114)
        self.assertGreater(119+5*5+20,5*7+114)
