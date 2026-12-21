"""Measure the 9 to 10 slot transition on a linked warm RF1000 at L20.

Pass ROOT NATIVE_ZIP ZIP_SHA256 TESTED_COMMIT. Identical Binary V2 G1s
with F3600, relative X increment of 8 steps, E increment of 2. Queue the
commands with real planning and timers. No RX line or TX time, external
PC, heater, UI or DMS. Report ceilings and motion over 7 X intervals per
command separately. See task0032-refill-trace.py for image checks.
"""
from argparse import ArgumentParser
import json
from pathlib import Path
import runpy
import sys


def run(timed,img,count):
    ad,pl=timed['admission'],timed['pl']
    c,x0=ad['warm'](img,20,timed['AdmissionCPU'])
    assert c.symget('Printer::extrusionOutput',1,4)==70
    timer=timed['MotionTimer'](c)
    g1=timed['G1Input'](img)
    rows=[]
    foreground=0
    for line in range(1,count+1):
        start,parsed,_=g1.decode(c,line,x0+8*line/c.primary_scale,line/128,True)
        c.run(g1.execute,limit=1_000_000)
        g1.pop(c)
        c.recording=False
        costs,_=c.costs(start,parsed,timer.foreground_cycle)
        foreground+=sum(costs.values())
        r=c.estimate
        assert (r['depth']==line-1 if line<=12 else 11<=r['depth']<line) and r['steps']==8,(line,r,[v['cap'] for v in rows])
        assert c.get(c.prepared_slot+pl.PRINT_LINE[1]['delta']+12,4)==2
        assert c.get(c.prepared_slot+pl.V_MAX,2)==r['maximum']
        rows.append(dict(command=line,depth=r['depth'],rate=r['rate'],cap=r['maximum'],published=c.publication))
    timer.finish()
    assert timer.stopped() and not c.grid.open and not c.grid.expected
    assert c.cy==foreground+timer.irq_cycles+timer.idle_cycles+timer.drain_cycles
    assert len(timer.x_edges)==len(timer.x_completed_rates)==8*count and len(timer.empty_at)==1
    assert c.symget('Printer::cartesianPlanner',4)==1000+8*count
    for i in [0,8]:
        assert c.symget('Printer::xyMotion',4,i,signed=True)==1000+8*count
    assert sum(s for _,s in timer.e_edges)==2*count
    for i,r in enumerate(rows):
        xs=timer.x_edges[8*i:8*i+8]
        rates=timer.x_completed_rates[8*i:8*i+8]
        assert xs[0]>r['published'] and all(a<b for a,b in zip(xs,xs[1:]))
        assert 0<max(rates)<=r['cap']
        r.update(first=xs[0],last=xs[-1],span=xs[-1]-xs[0],rates=rates)
    assert rows[-1]['rates'][-1]==0
    assert rows[9]['rate']>0 and rows[9]['rate']==rows[10]['rate']
    for r in rows:
        print(json.dumps(r,sort_keys=True))


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    arg=ArgumentParser(description=__doc__)
    arg.add_argument('root',type=Path)
    arg.add_argument('archive',type=Path)
    arg.add_argument('sha256')
    arg.add_argument('commit')
    sys.dont_write_bytecode=True
    load=runpy.run_path(str(Path(__file__).with_name('task0032-refill-trace.py')))['load']
    timed,img,identity=load(arg.parse_args())
    print(json.dumps(identity,sort_keys=True))
    run(timed,img,14)
