"""Attribute X timing on the adjacent-F controls from task0032-pace-rounding.

Pass ROOT NATIVE_ZIP ZIP_SHA256 TESTED_COMMIT and optionally a list of
depths, default 9. On the linked warm RF1000 split each X interval into
wait from the previous pulse to Timer1 compare, delay to IRQ entry,
nested work, and remaining work before the rising edge. This matches the
partition in task0044-step-variation. The last part includes the ISR
prologue. The arm rows refer to the preceding edge. For each nested
interrupt report vector, signed start relative to the preceding edge,
and elapsed cycles. Reads are the TCNT1 samples relative to that edge
with their accumulated nested work since the edge. No wire, real TX,
heater, UI or physical timing.
"""
from argparse import ArgumentParser
import json
from pathlib import Path
import runpy
import sys


def observe(timed,img,q,feed):
    tools=Path(__file__).parent
    probe=runpy.run_path(str(tools/'task0032-pace-avr.py'))['measure']
    from task0044_admission_timer import TIMER1
    edges=[]
    samples=[]
    compares=[]
    nested_irqs=[]

    class Timer(timed['MotionTimer']):
        def complete(self,frame):
            if len(self.irq_stack)>1:
                nested_irqs.append((self.t1_epoch,frame['vector'],frame['start'],self.cpu.cy))
            super().complete(frame)

    class Trace(timed['AdmissionCPU']):
        def read(self,addr):
            value=super().read(addr)
            if addr==0x84 and self.timer is not None:
                t=self.timer
                f=t.irq_stack[-1]
                samples.append((self.cy,t.t1_epoch,f['children']))
            return value

        def write(self,addr,value):
            rise=self.timer is not None and addr==0x31 and value&1 and not self.get(addr)&1
            super().write(addr,value)
            if addr==0x88 and self.timer is not None:
                t=self.timer
                f=t.irq_stack[-1]
                compares.append((self.cy,t.t1_epoch,t.t1_due,f['children']))
            if rise:
                t=self.timer
                frame=t.irq_stack[-1]
                assert t.x_edges[-1]==self.cy and frame['vector']==TIMER1
                edges.append((t.t1_epoch,frame['start'],frame['children'],self.cy))

    prefix=[65]+[8]*8 if q==9 else [8]*q
    row=probe(dict(timed,AdmissionCPU=Trace,MotionTimer=Timer),img,8,q,feed,prefix)
    assert len(edges)==sum(prefix)+8
    costs=[]
    arm=[]
    for (epoch,_,kids,previous),(due,start,nested,edge) in zip(edges[-8:-1],edges[-7:],strict=True):
        cost=(due-previous,start-due,nested,edge-start-nested)
        assert min(cost)>=0 and cost[0] and cost[-1]
        costs.append(cost)
        # Match the actual OCR1A publication that armed this compare,
        # excluding intermediate values written during ISR entry.
        matches=[(c,k) for c,e,d,k in compares if e==epoch and d==due]
        assert len(matches)==1
        write,children=matches[0]
        reads=[[c-previous,k-kids] for c,e,k in samples if e==epoch and previous<c<write]
        irqs=[[v,a-previous,b-a] for e,v,a,b in nested_irqs if e==epoch and a<write]
        assert sum(d for v,a,d in irqs if a<0)==kids
        assert sum(d for v,a,d in irqs)==children
        arm.append(dict(compareToEdge=previous-epoch,edgeToWrite=write-previous,nested=irqs,
                        childrenToWrite=children-kids,reads=reads,period=due-epoch))
    assert list(map(sum,costs))==row['gaps']
    totals=list(map(sum,zip(*costs)))
    assert sum(totals)==row['span']
    return dict(depth=q,feed=feed,cap=row['vMax'],span=row['span'],rates=row['rates'],
                waitEntryNestedOwn=totals,intervals=costs,arm=arm)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    arg=ArgumentParser(description=__doc__)
    arg.add_argument('root',type=Path)
    arg.add_argument('archive',type=Path)
    arg.add_argument('sha256')
    arg.add_argument('commit')
    arg.add_argument('depth',type=int,nargs='*')
    args=arg.parse_args()
    sys.dont_write_bytecode=True
    tools=Path(__file__).parent
    timed,img,identity=runpy.run_path(str(tools/'task0032-refill-trace.py'))['load'](args)
    r=runpy.run_path(str(tools/'task0032-pace-rounding.py'))
    key=r['PLANNERS'][identity['plannerSha256']]
    print(json.dumps(identity,sort_keys=True),flush=True)
    for q in args.depth or [9]:
        assert 2<=q<=9
        _,bits,a,b=r['PAIRS'][q-2]
        for offset in range(2):
            feed=r['as_float'](bits+offset)
            t=r['nominal'](feed)
            result=observe(timed,img,q,feed)
            expected=(a,b)[offset] if key=='legacyRate' else r['rate'](r['reordered'](t,q))
            assert result['cap']==expected
            print(json.dumps(result,sort_keys=True),flush=True)
