"""X44 #2995, independent individual-phase check on the 227-clock path."""
from unittest import TestCase

from joint import wait_settings as s
from joint.wait_fault_test import sample


def brute(m,t,shift):
    worst = [0]*4
    failed = 0
    for o in range(1,16385):
        flag = 1<<(o-1)
        if not flag&s.term.COMMON:
            continue
        b = 1+(o+63)%4096
        cost = (654,740,723,723)[((b-o-64)//4096)%4]
        pending = {(0,False,False,False)}
        while pending:
            n,x,y,z = pending.pop()
            when = m+(0,2,4,6,7,9,14)[n+x+y+z]+x*cost+y*85+z*227+n*82
            if not x and when>=b:
                pending.add((n,True,y,z))
            if not y and when>=o:
                pending.add((n,x,True,z))
            if not z and when>=t:
                pending.add((n,x,y,True))
            if when+33>=(n+2)*640+shift:
                failed |= flag
            else:
                worst[n] = max(worst[n],when)
                if when+82>=(n+1)*640+(shift if n else 0):
                    pending.add((n+1,x,y,z))
    return failed,worst


class Settings(TestCase):
    def test_selected_phases(self):
        for m in (1216,1246,1312,1414):
            info = s.check(s.SET,m)
            self.assertEqual(info['timer'],m+85)
            self.assertEqual(brute(m,m+85,info['shift']),(0,info['selections']))
            if m>=1246:
                self.assertEqual(brute(m,m+85,m-1247)[0],s.term.COMMON)
            self.assertLess(info['end'],2560+info['shift'])

    def test_prices(self):
        for tx in (74,84):
            case = sample(tx)[0]
            rows = s.audit(case,{})
            full = rows['regular'][0]
            self.assertEqual((full['third'],full['timer']),(1364+tx,1415+tx))
            self.assertEqual(rows['regular'][6]['shift'],tx-18)
            self.assertEqual(rows['intervalAtLeast40'][1]['shift'],tx-30)
            self.assertTrue(all('Long' not in v['mode'] for v in rows['regular']))
            self.assertRaises(AssertionError,s.audit,case,{s.SET:[]})

    def test_horizon(self):
        self.assertRaises(AssertionError,s.check,s.SET,1448)
        self.assertRaises(AssertionError,s.check,s.SET,1149)
        self.assertRaises(KeyError,s.check,s.term.IN,1300)
        self.assertEqual(s.check(s.SET,1447)['timer'],1532)
