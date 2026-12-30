"""Branch guards and event-by-event comparison with actual phase pairs."""
from unittest import TestCase
from unittest.mock import patch

from joint import wait_activepair as pair


def reference(m,t):
    worst = [0]*4
    failed = 0
    for o in range(1,16385):
        b = (o+63)%4096+1
        if min(o,b)<1532:
            continue
        cost = (654,740,723,723)[((b-o-64)//4096)%4]
        pending = {(0,False,False,False)}
        while pending:
            n,x,y,z = pending.pop()
            when = m+(0,1,2,7,9,11,12)[n+x+y+z]+x*cost+y*85+z*149+n*82
            if not x and when>=b:
                pending.add((n,True,y,z))
            if not y and when>=o:
                pending.add((n,x,True,z))
            if not z and when>=t:
                pending.add((n,x,y,True))
            if when+33>=(n+2)*640:
                failed |= 1<<(o-1)
            else:
                worst[n] = max(worst[n],when)
                if when+82>=(n+1)*640:
                    pending.add((n+1,x,y,z))
    return failed,worst


class Pair(TestCase):
    def test_calendar(self):
        for tail in (483,487):
            row = pair.window(tail,675)
            m = 84+tail+675
            self.assertEqual(row['agePlusCounter'],5997-m)
            self.assertEqual(row['counter'],2995-m)
            self.assertEqual(row['timer'],m+1)
            self.assertEqual(row['firstRead'],m+33)
            self.assertEqual(reference(m,m+1),(0,row['selections']))
            self.assertEqual(reference(m,m)[0],pair.term.COMMON)
            self.assertEqual(reference(m,1465),(0,row['at1465']+[0]))
            self.assertEqual(row['lastReturn'],row['selections'][-1]+82)

    def test_reject_other_classes(self):
        data = dict(machineCodes=[104,105,110,114,400],v2Packets=259,bedZero=True,
                    f1=677,longCallers=['0x711a'],settingsCLIReachable=False)
        fees = [669,675,676,752]
        self.assertEqual(pair.join(data,fees),675)
        for k,v in (('machineCodes',[104,105,110,114,116,400]),('bedZero',False),
                    ('longCallers',['0x711a','0x363fa']),('settingsCLIReachable',True)):
            self.assertRaises(ValueError,pair.join,data|{k:v},fees)
        self.assertRaises(ValueError,pair.join,data,[669,676,675,752])
        self.assertRaises(ValueError,pair.window,501,675)
        self.assertRaises(ValueError,pair.window,487,676)
        with patch.object(pair.term,'TICKS',148):
            self.assertRaises(AssertionError,pair.window,487,675)

    def test_reject_reports(self):
        for label in pair.PINS:
            for raw in (b'',label.encode()+b' {}\n','',None):
                self.assertRaises(ValueError,pair.checked,label,raw)
        self.assertRaises(ValueError,pair.checked,'WAIT_ACTIVECUT',b'')
