"""X44 #2995, the only interruptible beginSenseOffsetSelection entry.

Run check(archive,root) and the separate park check for the combined pass.
"""
from functools import partial
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import zmove, zmove_park

fault = zmove.fault
PAIRS = {(0xec24,0x24712),(0xec26,0x24710),(0xec26,0x24712)}
CALLERS = {0x1348e,0x277d0,0x281a0}


def anchors(ins):
    op = partial(fault.dms.axes.op,ins)
    assert all(op(p)==('call','0x24700') for p in CALLERS)
    assert [op(p) for p in (0x1331e,0x277a0,0x24710,0x24712,0x24714,0x24716,0x2471c,
                            0x2471e,0x24738,0x2473a,0x2473c,0x24770)]==[
        ('cli',''),('cli',''),('in','r16, 0x3f'),('cli',''),('in','r17, 0x3f'),
        ('cli',''),('ldi','r28, 0x32'),('ldi','r29, 0x04'),('out','0x3f, r17'),
        ('ldi','r30, 0x28'),('ldi','r31, 0x04'),('out','0x3f, r16')]
    assert [op(p) for p in (0x28164,0x28166,0x28168,0x2816c,0x2816e,
                            0x28172,0x2817c,0x28186,0x2818e,0x2819a,0x2819e)]==[
        ('ldi','r24, 0x01'),('ldi','r25, 0x00'),('call','0x9f90'),('and','r24, r24'),
        ('brne','.+2'),('call','0x27c82'),('call','0x27aaa'),('call','0x1e656'),
        ('call','0x27c82'),('sts','0x0a9d, r24'),('cpse','r15, r1')]
    assert [op(p) for p in range(0x24700,0x24710,2)]==[
        ('push',f'r{i}') for i in (12,13,14,15,16,17,28,29)]
    assert [op(p) for p in range(0x24772,0x24782,2)]==[
        ('pop',f'r{i}') for i in (29,28,17,16,15,14,13,12)]


def graph_check(archive,code,ins,irq,g,r,c):
    anchors(ins)
    fault.reject_changes(anchors,ins,{0x1348e:'0x24702',0x277d0:'0x24702',0x281a0:'0x24702',
        0x24710:'r16, 0x3e',0x24738:'0x3f, r16',0x2473c:'r31, 0x0a',0x28164:'r24, 0x00',
        0x28168:'0x9f92',0x2816c:'r24, r25',0x2816e:'.+4',0x2819a:'0x0a35, r24'})
    # Rebuild the qualified AllOutputs drain, idle Timer1 and COMPA cost.
    idle = zmove.graph_check(archive,code,ins,irq,g,r,c)
    assert idle['earlyA']==162
    op = partial(fault.dms.axes.op,ins)
    graph = None,g,r,c
    assert r[0x24700]==CALLERS
    zmove.motors.chain(r,*range(0x24700,0x2471a,2))

    # The settings and stop paths already have I clear at the call.
    # Every backward edge must arrive from the same masked region.
    for site,stop,count in ((0x1348e,0x1331e,5),(0x277d0,0x277a0,20)):
        seen,todo = set(),[site]
        while todo:
            p = todo.pop()
            if p==stop or p in seen:
                continue
            assert r[p] and len(seen)<count
            assert p==site or op(p)[0] in ('lds','sts','and','rjmp','brne','brcc','brcs',
                                             'cpi','subi','ldi')
            seen.add(p)
            todo.extend(r[p])
        assert len(seen)==count and any(stop in r[p] for p in seen)
        assert not {p for p in seen if op(p)[0]=='sts' and op(p)[1].startswith('0x005f,')}

    # On the third path check every predecessor back to the successful
    # wait, including the read-only admission callees.
    zmove.motors.chain(r,0x28164,0x28166,0x28168,0x2816c,0x2816e,0x28172,
        0x28176,0x28178,0x2817c,0x28180,0x28182,0x28186,0x2818a,0x2818e,0x28192,
        0x28194,0x28198,0x2819a,0x2819e,0x281a0)
    assert g[0x2816e]=={0x28170,0x28172}
    path = fault.ticket.reachable(graph,0x28172,{0x28170,0x28278,0x282e4,0x281a4,0x281a0})
    assert {q for q in path if op(q)[0] in ('st','sts','std','out')}=={0x2819a}
    assert path&c.keys()=={0x28172,0x2817c,0x28186,0x2818e,0x27ab6,0x27abe,0x7154}
    # The seven foreground openings are before the return, even if
    # SREG restore is delayed by one POP. The stores use the two
    # fixed sensor objects, both strictly below the E and motion bytes.
    tail = fault.ticket.reachable(graph,0x24700,set())
    assert {p for p in tail if op(p)[0]=='sts'}=={0x1ebd8,0x1ebe4,0x1ebe8,0x1ebf6}
    assert not zmove.motors.stores(op,tail,zmove.motors.E|zmove.motors.MOTION)
    assert tail&c.keys()=={0x24718,0x24762}
    for p in tail:
        if op(p)[0] in ('st','std'):
            assert 0x24724<=p<=0x2476e
            arg = op(p)[1].split(',')[0].split('+')
            base = {'y':0x432,'z':0x428}[arg[0]]
            assert 0x428<=base+(int(arg[1]) if len(arg)>1 else 0)<=0x44b
    zmove.motors.chain(r,*range(0x24770,0x24784,2))
    return dict(conditional=True,releaseProof=False,masked=2,earlyA=idle['earlyA'])


def check(archive,root):
    build = fault.builds.inspect(archive)
    task = partial(graph_check,archive,build.flash[:build.text_size])
    with patch.object(fault,'check_graph',task):
        return fault.prepare(archive,root)


class Proof(zmove_park.Proof):
    def timelines(self,case,key,split):
        for prices,times,when,slots,a,o in super().timelines(case,key,split):
            if key in PAIRS:
                assert a==231
                a = 162
            yield prices,times,when,slots,a,o


if __name__=='__main__':
    source,archive = (Path(s).resolve() for s in sys.argv[1:])
    print(check(archive,source))
