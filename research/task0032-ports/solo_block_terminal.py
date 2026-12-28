"""Last X gap and signed drain on #2995 Solo. See solo_block_terminal.md."""
from bisect import bisect_left, bisect_right
from itertools import chain
from math import isqrt
from pathlib import Path
import runpy
import sys
from unittest.mock import patch
from zipfile import ZipFile

import networkx as nx
import solo_timer_carry as carry
from solo_block_service import (AUTO, BASE, CAP, CLOCK, G, LARGE, N, PROFILES, Q, UNIT, V_MAX,
                                ceil, terminal, timing, transfer)


def publication(g, ins, cost, target):
    # From SBI inclusive through return from the interior queued lead call.
    # Retain all call contexts, including paths not taken by the final G1.
    assert ins[0x2d65e][1]=='sbi' and target(ins[0x2d9a6][2])==0x312a8
    begin={u for u in g if u[0]==0x2d65e}
    finish={u for u in g if u[0]==0x2d9aa}
    assert len(g)==38254 and len(begin)==len(finish)==3
    later=begin.union(*(nx.descendants(g,u) for u in begin))
    prior=finish.union(*(nx.ancestors(g,u) for u in finish))
    frag=g.subgraph(later & prior)
    assert len(frag)==2927 and finish <= later and begin <= prior
    assert {u for u in frag if not frag.in_degree(u)}==begin
    assert {u for u in frag if not frag.out_degree(u)}==finish
    own,arms={},{}
    for u in nx.topological_sort(frag):
        own[u]=max((own[v]+cost(ins[v[0]][1]) for v in frag.pred[u]),default=0)
        arms[u]=max((arms[v]+int(v[0]==carry.ARM) for v in frag.pred[u]),default=0)
    assert (max(own.values()),max(arms.values()))==(1284,1)
    return max(own.values())


def response(q,own):
    a,b,o,rx,tx=[q[str(v)]['ownCpuBodyCycles']+10 for v in (21,22,23,25,26)]
    assert (a,b,o,rx,tx)==(262,1567,87,86,90)
    t=own
    while True:
        work=(own+(3+t//2470)*a+(2+t//4096)*b+(2+t//16384)*o
              +(4+t//640)*(rx+tx))
        if work==t:
            return work
        assert t<work<=19551
        t=work


def ending(price,delay):
    first,b,drain=[price[k] for k in ('first','block','drain')]
    assert (first,b,drain)==(19585,6666,18530)
    assert PROFILES[-1][:3]==(6392,7,1) and BASE[-1]==N-7
    # The final step stays inside this G1. The preceding root and
    # the rest-triangle denominator are both bounded by floor(sqrt(G)).
    separation=ceil(2*CLOCK,isqrt(G))
    assert separation==47338 and separation-delay==27787>first
    ends={item[0] for item in PROFILES}
    for slope in (G,transfer()):
        # Upper side can only improve if a partial gap is also counted.
        assert terminal(price,0,AUTO,slope)[0]==(-4,1)
        elapsed=0
        reference=[]
        forward=[]
        for d in range(N+1):
            i=N-d
            if d>=2 and i+1 not in ends:
                elapsed+=ceil(CLOCK,min(V_MAX,isqrt((d-1)*slope)))
            lead=min(CAP,ceil(min(V_MAX,isqrt((d+1)*slope))*LARGE,Q))
            base=len(BASE)-bisect_right(BASE,i)
            reference.append(1+lead-base-max(0,ceil(elapsed-first,b)))
            if d:
                # If the last nonzero lead drops to 0 leaving p>=1,
                # the oriented balance just before that release was >=2.
                # Trace back to its last upward crossing, then include
                # the release itself in the net change. No pulse is
                # charged after that crossing back below two.
                base=len(BASE)-bisect_left(BASE,i)
                time=max(elapsed,separation-delay)
                forward.append(1+base+ceil(base*AUTO,UNIT)-max(0,ceil(time-first,b)))
        assert max(forward)<=0
        assert [d for d,x in enumerate(reference) if x>3]==[1]
        assert reference[0]==3
        # The only publication at N-1 is the penultimate lead.
        reference[1]-=max(0,ceil(separation-delay-first,b))
        assert max(reference)==3
        print('D',slope,'own',1284,'with preemption',delay,
              'remaining',separation-delay,'terminal',(-max(reference),1),'drain',drain+2*b)
    assert drain+2*b==31862


def traces(block,gap,supply,phase):
    from solo_block_finish import records
    from solo_block_jitter import inputs, traces as jobs
    rows=[]
    for name,d in chain(jobs('reference',block,gap,supply),records(phase)):
        if d['blockFeed']!=5880:
            continue
        x=[t for t,axis,sign,rise,*_ in d['pulses'] if t>d['commands'][7] and axis==0 and sign and rise]
        updates,drain=inputs(d)
        at=updates[-2][0]
        motor=[(t,sgn) for t,sgn,rise,*_ in d['extruder'] if rise]
        assert len(x)==N and updates[-2][1] is not None
        assert x[-2]<at<x[-1]<updates[-1][0]<drain
        assert updates[-2][2][-1]==2
        assert len([r for r in updates if x[-2]<r[0]<x[-1]])==1
        assert at-x[-2]<=19551 and x[-1]-at>=27787
        assert sum(sign for t,sign in motor)==734
        pending=sum(sign for t,sign in motor if t>=drain)
        assert -3<=pending<=0 and motor[-1][0]-drain<=31862
        rows.append((at-x[-2],x[-1]-at,pending,motor[-1][0]-drain))
    assert len(rows)==23 and min(r[2] for r in rows)==-3
    print('23 histories',[(min(col),max(col)) for col in zip(*rows)])


def run(root,archive,*folders):
    src=root/'tools/task0034'
    sys.path[:0]=[str(src),str(root/'tools/task0032')]
    irq=runpy.run_path(str(src/'irq-mask-cfg.py'))
    results=[]
    def check(g,start,ins):
        results.append(publication(g,ins,irq['cost'],irq['target']))
        return irq['timer1_exclusion'](g,start,ins)
    with archive.open('rb') as f:
        assert carry.file_digest(f,'sha256').hexdigest()==carry.ARCHIVE
    git=lambda *args:carry.subprocess.check_output(['git',*args],cwd=root).strip()
    assert git('rev-parse','HEAD').decode()==carry.COMMIT
    assert not git('status','--porcelain','--','tools','Repetier')
    with ZipFile(archive) as z, patch.dict(irq['inventory'].__globals__,timer1_exclusion=check):
        assert carry.sha256(z.read(carry.BOARD+'/build/Repetier.ino.elf')).hexdigest()==carry.ELF
        irq['inventory'](z,carry.BOARD,constant_pwm=True)
        q,price=timing(z)
    own,=results
    ending(price,response(q,own))
    if folders:
        traces(*folders)
    print('releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv) not in (3,7):
        raise SystemExit('Pass the same arguments as for solo_block_positive.py')
    run(*(Path(x).resolve() for x in sys.argv[1:]))
