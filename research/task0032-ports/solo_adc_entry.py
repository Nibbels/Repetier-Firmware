"""Initial ADC readiness and counter alignment from application entry on Solo #2995."""
from itertools import chain
from pathlib import Path
import runpy
import sys
from unittest.mock import patch
from zipfile import ZipFile

import networkx as nx
import solo_timer_carry as carry
import solo_tx_grid as grid


def entry(z,context,ins,target):
    grid.startup(z,ins,target)
    main=context[0x359cc,0]['graph']
    g=nx.DiGraph()
    g.add_edges_from((u[0][0],v[0][0]) for u,v in main.edges)
    def op(pc):
        return ins[pc][1],ins[pc][2].split(';')[0].strip().lower()
    def stores(a):
        return {p for p in ins if op(p)[0]=='sts' and op(p)[1].startswith('0x%04x,'%a)}
    assert stores(0x7a)=={0x35a9e,0x35f24,0x35f66,0xe13e}
    assert stores(0x4cd)=={0x35ece,0xe102,0xe34a}
    assert op(0x35ece)==('sts','0x04cd, r1')
    assert op(0x35f22)==('ldi','r24, 0xd7')
    assert op(0x35f24)==('sts','0x007a, r24')
    assert op(0x35f28)==('lds','r24, 0x007a')
    assert op(0x35f2c)==('sbrc','r24, 6') and target(ins[0x35f2e][2])==0x35f28
    assert [op(p) for p in (0x35f30,0x35f34,0x35f60,0x35f64,0x35f66)]==[
        ('lds','r24, 0x0078'),('lds','r25, 0x0079'),('lds','r24, 0x007a'),
        ('ori','r24, 0x50'),('sts','0x007a, r24')]
    # Collapse contexts only to add possible paths. Each milestone must
    # still dominate the next one. Ignore every delay except the loops.
    chain_pc=[0x359cc,0x35ece,0x35f22,0x35f24,0x35f28,0x35f2c,0x35f30,0x35f34,
              0x35f60,0x35f64,0x35f66,0x36014,0x36016,0x36018,0x3601e,0x36020,
              0x36022,0x36146,0x3614e]
    dom=nx.immediate_dominators(g,chain_pc[0])
    path=[chain_pc[-1]]
    while path[-1]!=chain_pc[0]:
        path.append(dom[path[-1]])
    assert [p for p in reversed(path) if p in chain_pc]==chain_pc
    assert not nx.has_path(g,0x36014,0x35f66)
    for pc in (0x36018,0x36022):
        assert [op(pc-4),op(pc-2)]==[('ldi','r24, 0x88'),('ldi','r25, 0x13')]
        assert op(pc)[0]=='call' and target(ins[pc][2])==0x8a7e
    assert [op(p) for p in range(0x8a7e,0x8a86,2)]==[('add','r24, r24'),('adc','r25, r25')]*2
    assert op(0x8a86)==('sbiw','r24, 0x01') and op(0x8a88)[0]=='brne'
    assert target(ins[0x8a88][2])==0x8a86 and op(0x8a8a)[0]=='ret'
    wait=2*(4*(0x1388<<2)-1)
    assert wait==159998 and wait>14*128
    print('ADSC to B enable >=',wait,'first slack >=',wait-14*128,flush=True)


def linked(root,archive):
    src=root/'tools/task0034'
    sys.path[:0]=[str(src),str(root/'tools/task0032')]
    load=lambda name:runpy.run_path(str(src/(name+'.py')))
    irq=load('irq-mask-cfg')
    mask=load('foreground-irq-masks')
    ctx=load('contextual-stack-diagnostic')
    from solo_steady_timer0 import pwm
    complete=[]
    def measure(g,ins):
        if len(g)==17013:
            start,=(u for u in g if not g.in_degree(u))
            assert start[0]==0xde92 and pwm(g,start,ins)==(153,72)
            complete.append('pwm')
        return irq['admission_blocked_states'](g,ins)
    def via(ins,labels,contexts,*args,**kw):
        entry(z,contexts,ins,irq['target'])
        complete.append(True)
        return mask['analyze'](ins,labels,contexts,*args,**kw)
    with archive.open('rb') as f:
        assert carry.file_digest(f,'sha256').hexdigest()==carry.ARCHIVE
    git=lambda *args:carry.subprocess.check_output(['git',*args],cwd=root).strip()
    assert git('rev-parse','HEAD').decode()==carry.COMMIT
    assert not git('status','--porcelain','--','tools','Repetier')
    with ZipFile(archive) as z, patch.dict(mask['inventory'].__globals__,analyze=via):
        assert carry.sha256(z.read(carry.BOARD+'/build/Repetier.ino.elf')).hexdigest()==carry.ELF
        with patch.dict(irq['inventory'].__globals__,admission_blocked_states=measure):
            irq['inventory'](z,carry.BOARD,constant_pwm=True)
        mask['inventory'](z,carry.BOARD,ctx['fg'],irq,price_eeprom=True)
    assert complete==['pwm',True]


def margin(d):
    from solo_route_check import clocks
    clocks(d)
    pwm=d['rows']['22']
    assert len(pwm)>64 and not d['adcLost']
    assert all(end<due+4096 for due,start,store,end in pwm)
    # Omit the next service's entry delay and use the preceding RETI.
    slack=min(b[0]+153-(a[-1]-72)-1792 for a,b in zip(pwm,pwm[1:]))
    assert slack>0
    return slack


def controls(d):
    pwm=d['rows']['22']
    assert pwm[0][2]<pwm[0][0]+2528
    for target,index,value in ((pwm[0],3,pwm[0][0]+2529),
                               (d['published'][0],0,31),
                               (d,'restarts',len(pwm))):
        old=target[index]
        try:
            target[index]=value
            margin(d)
        except AssertionError:
            pass
        else:
            raise AssertionError('counterexample not detected')
        finally:
            target[index]=old
    old=pwm[0][3]
    try:
        pwm[0][3]=pwm[0][0]+2528
        assert margin(d)==1
    finally:
        pwm[0][3]=old


def check(block,gap,supply,phase):
    from solo_block_finish import records
    from solo_block_jitter import traces
    results=[]
    for name,d in chain(traces('reference',block,gap,supply),records(phase)):
        if d['blockFeed']!=5880:
            continue
        pwm=d['rows']['22']
        slack=margin(d)
        if not results:
            controls(d)
        results.append((len(pwm),len(d['published']),slack,max(e-f for f,_,_,e in pwm)))
    assert len(results)==23
    totals=(sum(r[0] for r in results),sum(r[1] for r in results),
            min(r[2] for r in results),max(r[3] for r in results))
    assert totals==(797111,24899,1662,867)
    print('23 runs, 3 rejected edits, 1 boundary',totals,flush=True)


if __name__=='__main__':
    if not __debug__ or len(sys.argv) not in (3,7):
        raise SystemExit('Pass the same arguments as for solo_block_positive.py')
    linked(*map(Path,sys.argv[1:3]))
    if len(sys.argv)>3:
        check(*map(Path,sys.argv[3:]))
    print('releaseProof=False')
