from unittest import TestCase
from unittest.mock import patch

from joint import wait_rxturnspan as a, wait_rxmorespan_test as old


class TurnSpan(TestCase):
    def setUp(self):
        self.first=a.copy.FIRST
        self.row=dict(firstByte=self.first,at=self.first-2112)
        self.calendar=a.grid.calendar(self.row['at'],self.first+15359)
        self.point=dict(count=11,at=a.copy.AT,nextO=self.first+6972,nextT=self.first+7080)
        self.plain=old.MoreSpan.plain
        self.front=old.MoreSpan.curve
        self.clock=dict(booking=3202,wide=[555,557,558,734,791,793],
                        service=dict(compa=1050,compb=1368,overflow=1453),
                        pulse=self.first+2448,off=self.first+4918,
                        inside=[240,242,244,349,406,408])

    def price(self,**changes):
        with patch.object(a,'split'):
            return a.n107(self.row,{},self.point|changes,self.calendar,
                          {'fall':self.plain},self.front,self.clock)

    def test_return(self):
        result=self.price()
        self.assertEqual(result['head']['byRun'],[1159,1417,1556])
        self.assertEqual(result['after'],[1145,1573,1712])
        self.assertEqual(result['second']-self.first,9734)
        self.assertRaises(ValueError,self.price,nextT=self.first+6800)

    def test_other_overflow(self):
        self.calendar[1].append((7966,self.first+14000,80))
        self.assertRaises(AssertionError,self.price)

    def test_n121(self):
        n=121
        t=a.grid.TIMES[n-107]
        entry=dict(firstByte=t,at=t-3282,nextT=t-1337,nextA=t-2165,
                   nextB=t-437,nextO=t+7691,skip=False,enabled=1,flags=0,
                   mask=519,irq=0,pending=0,neutral=True,sticky=False,fifo=0)
        calendar=a.grid.calendar(entry['at'],t+15359)
        graph=dict(paths=dict(plain=self.plain|dict(full=1382,head=163)))
        shape=a.x.trajectory(n)
        def trial(**changes):
            with patch.object(a.x,'bind',return_value=shape):
                return a.motion(entry|changes,graph,self.front,calendar)[1]
        self.assertEqual(trial()['flags'][-1]-t-15359,4)
        self.assertLess(trial()['priorEnd'],t)
        self.assertRaises(ValueError,trial,nextT=entry['nextT']-4)
        self.assertRaises(ValueError,trial,nextA=t-1039)
        self.assertRaises(ValueError,trial,flags=4)

    def test_pins(self):
        self.assertRaises(ValueError,a.s.load,'TURNX',b'WAIT_RXTURNX {}\n',a.PINS['TURNX'])
        self.assertEqual(a.PINS['TURNGRID'],a.fg.PINS['TURNGRID'])

    def test_quiet_stop(self):
        row=dict(at=-2079,nextA=-702,firstByte=0,nextT=178,nextB=194,nextO=12418,
                 irq=0,flags=0,mask=519,fifo=0)
        self.assertEqual(a.quiet_stop(row,self.front),-297)
        for key in ('nextT','nextB','nextO'):
            self.assertRaises(ValueError,a.quiet_stop,row|{key:-1},self.front)
        for change in (dict(fifo=1),dict(nextA=-405),dict(irq=1),dict(flags=1)):
            self.assertRaises(ValueError,a.quiet_stop,row|change,self.front)

    def test_retiring_off(self):
        t=a.grid.TIMES[14]
        entry=dict(firstByte=t,at=t-3282,nextT=t-1337,nextA=t+600,
                   nextB=t-437,nextO=t+7691,skip=False,enabled=1,flags=0,
                   mask=519,irq=0,pending=0,neutral=True,sticky=False,fifo=0)
        calendar=a.grid.calendar(entry['at'],t+15359)
        graph=dict(paths=dict(plain=self.plain|dict(full=1382,head=163)))
        with patch.object(a.x,'bind',return_value=a.x.trajectory(121)):
            self.assertRaises(ValueError,a.motion,entry,graph,self.front,calendar)
            _,clock=a.motion(entry,graph,self.front,calendar,retiring=True)
            self.assertEqual(clock['off'],t+600)
            self.assertEqual(clock['priorEnd'],t+600+clock['service']['compa']+145)
            self.assertRaises(ValueError,a.motion,entry|dict(pending=1),graph,self.front,
                              calendar,retiring=True)
