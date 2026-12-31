"""Credit timing, deadline edges and event ownership for the N238 replay."""
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from joint import wait_rxforkforward as f
from solo_endpoint_binary import packets


def entry(ms=275):
    start=f.FIRST[ms]-640
    origin=start-ms*16000
    state=SimpleNamespace(ms=ms,cy=f.C+f.boot.boot.motion.CUTS[ms][0],mem=bytearray(256),
                          pause_origin=origin,received=[None]*4974,reads=[None]*4974,
                          sent=[None]*222+[(237,origin-14080,origin)],
                          acked=[None]*218+[(n,origin-640) for n in range(233,238)],
                          host=[],fifo=[],packets=packets())
    for i in range(5):
        lo=start+14080*i
        state.sent.append((238+i,lo,lo+14080))
        state.host.extend((lo+(j+1)*640,b) for j,b in enumerate(state.packets[223+i]))
    state.ready_next=state.sent[-1][2]
    return state


def received(delta,extra,age):
    state=entry()
    f.rephase(state,delta)
    end=state.ready_next
    lo=end+extra
    state.acked.append((238,lo-640))
    state.sent.append((243,lo,lo+14080))
    state.host.extend((lo+(j+1)*640,b) for j,b in enumerate(state.packets[228]))
    state.received.extend(state.host)
    state.reads.extend((t,t+33,b) for t,b in state.host)
    t,b=state.host[-1]
    state.reads[-1]=(t,t+age,b)
    state.cy=t+1919
    return state


def idle():
    src=SimpleNamespace(rows={17:[]},pulses=[],e_edges=[],depths=[])
    flags=[100001*i+f.C for i in range(5)]+[f.C+447343]
    cpu=SimpleNamespace(rows={17:[(t,t+1,t+1000) for t in flags]},
                        claims=[(t+50,3171+65*(i+1)) for i,t in enumerate(flags[:5])],
                        depths=[(t+120,6,5,0) for t in flags[:4]],posts=[],e_edges=[],
                        pulses=[(flags[-1]+600,0,True,True)])
    return src,cpu


class Forward(unittest.TestCase):
    def test_endpoints(self):
        for ms in (275,500):
            for d in (-320,0,319):
                cpu=entry(ms)
                first=f.FIRST[ms]+d
                f.rephase(cpu,d)
                self.assertEqual([t for t,_ in cpu.host],list(range(first,first+70400,640)))
                self.assertEqual(cpu.sent[-1][2],cpu.ready_next)
                self.assertEqual(cpu.ready_next,first+109*640)
                self.assertEqual(cpu.acked[-1],entry(ms).acked[-1])

    def test_reject_invalid_cut(self):
        for d in (-321,320,0.0,True):
            with self.assertRaises(ValueError):
                f.rephase(entry(),d)
        for field,value in [('cy',f.FIRST[275]-320),('fifo',[1]),('pause_origin',0),('ready_next',0)]:
            cpu=entry()
            setattr(cpu,field,value)
            with self.assertRaises(ValueError):
                f.rephase(cpu,-320)
        cpu=entry()
        cpu.acked[-1]=(237,cpu.ready_next)
        with self.assertRaises(ValueError):
            f.rephase(cpu,0)

    def test_deadlines_and_credit(self):
        for d in (-320,0,319):
            for gap in (0,81):
                cpu=received(d,gap,1279)
                self.assertEqual(f.verify_wire(cpu,d),(1279,131,cpu.cy))
                cpu.acked[-1]=(238,cpu.acked[-1][1]+1)
                with self.assertRaises(ValueError):
                    f.verify_wire(cpu,d)
            for age in (32,1280):
                with self.assertRaises(ValueError):
                    f.verify_wire(received(d,0,age),d)

    def test_missing_or_changed_byte(self):
        cpu=received(3,0,44)
        cpu.cy-=1
        with self.assertRaises(ValueError):
            f.verify_wire(cpu,3)
        cpu.cy+=1
        cpu.reads[-2],cpu.reads[-1]=cpu.reads[-1],cpu.reads[-2]
        with self.assertRaises(ValueError):
            f.verify_wire(cpu,3)
        cpu.reads.pop()
        with self.assertRaises(ValueError):
            f.verify_wire(cpu,3)

    def test_motion_and_hold(self):
        ticks=[(i*4000,i*4000+10,i*4000+3100) for i in range(22)]
        src=SimpleNamespace(t=0,rows={17:[],21:[]},pulses=[],e_edges=[])
        times=(24100,26900,52100,54900,80100,82900,85600)
        compa=[(t,t,t+fee) for t,fee in zip(times,(231,145,231,168,183,231,145))]
        cpu=SimpleNamespace(rows={17:ticks,21:compa},pulses=[(t+50,0,True,True) for t,_,_ in ticks],
                            e_edges=[(t+62,d,True,231) for t,d in [(24100,1),(52100,1),(82900,-1)]],
                            posts=[(52000,0x4d0,1,0),(52004,0x4d1,1,0)])
        self.assertEqual(f.active(src,cpu,128)['held'],54900+168-128)
        cpu.posts.append((83000,0x4d1,0,0))
        with self.assertRaises(AssertionError):
            f.active(src,cpu,128)
        cpu.posts.pop()
        cpu.rows[21][2]=(51900,51900,52131)
        with self.assertRaises(AssertionError):
            f.active(src,cpu,128)

    def test_warmups(self):
        src,cpu=idle()
        self.assertEqual(f.idle(src,cpu,f.C+399000)['margin'],1004)
        cpu.claims.pop(1)
        with self.assertRaises(AssertionError):
            f.idle(src,cpu,f.C+399000)
        for field,items in [('posts',[(f.C+399000,)]),('e_edges',[(f.C+445000,)]),('depths',[])]:
            src,cpu=idle()
            setattr(cpu,field,items)
            with self.assertRaises(AssertionError):
                f.idle(src,cpu,f.C+399000)

    def test_shift_counts(self):
        rows={i:dict(peak=477,held=51839,flag8103=59691,flag8108=81900) for i in f.SHIFTS}
        rows[1].update(peak=478,held=51840,flag8103=59690,flag8108=81899)
        a=f.summarize(275,rows)
        self.assertEqual((a['lateHold'],a['early8103'],a['early8108']),(1,1,1))
        self.assertEqual(a['worst']['delta'],1)
        del rows[-320]
        with self.assertRaises(ValueError):
            f.summarize(275,rows)

    def test_invalid_run(self):
        with patch.object(f.win,'simulate',side_effect=AssertionError):
            with self.assertRaises(ValueError):
                f.run(*range(5))
            with self.assertRaises(ValueError):
                f.run(*range(6),jobs=0)
