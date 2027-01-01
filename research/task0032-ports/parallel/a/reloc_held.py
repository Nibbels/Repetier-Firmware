"""X44 #3006/#1442. Conditional response of queued V1 slots and held E.
Use after reloc_native_pair, reloc_bound and D solo6 at c2775f75.
Arguments: Arduino ZIP, native ZIP, pilot folder, native folder. No replay.
"""
from argparse import ArgumentParser
from bisect import bisect_right
from hashlib import sha256
from itertools import pairwise,product
import json
from pathlib import Path
from zipfile import ZipFile

import reloc_six as six
from reloc_cover import ARDUINO,NATIVE,NATIVE_ELF

BOARD='RF2000-X44'
OWN_ELF='b324bad2661b31782bf024d73192efb81e17c0f8624a6db87d28c78119c7ffcb'
H=42500
WIRE=640


def ceil(a,b):
    return (a+b-1)//b


def demand(args):
    # The Arduino report gives the *own* body. The transfer to the second
    # executable relies on the separate flash/table/ISR comparison.
    final=('78a96fe7ba4edc5f2908aedf3a4604f1ad2c786110e41f0b335129613b82c16c',
           '256ec42e4d358db4c5e7ee6a87befb66596ba690b268efa5d7d87ff9ac78aabb')
    a,n = final if sha256(args.arduino.read_bytes()).hexdigest()==final[0] else (ARDUINO,NATIVE)
    for path,pin,elf in [(args.arduino,a,OWN_ELF),(args.native_zip,n,NATIVE_ELF)]:
        assert sha256(path.read_bytes()).hexdigest()==pin
        with ZipFile(path) as z:
            assert sha256(z.read(BOARD+'/build/Repetier.ino.elf')).hexdigest()==elf
    with ZipFile(args.arduino) as z:
        def board(name):
            return json.loads(z.read(name+'.json'))['boards'][BOARD]
        irq=board('task0032/irq-cpu')
        mask=board('a73-linked')['foregroundMask']
        tail=board('task0032/compare-tail')
        budget=irq['17']['conditionalOwnCpuBudget']
        assert budget['elfSha256']==OWN_ELF
        for name,pin in budget['sourceSha256'].items():
            assert sha256(z.read(BOARD+'/build/sketch/'+name)).hexdigest()==pin
    assert set(irq)==set('17 21 22 23 25 26 32'.split())
    assert budget['closedConditionalGraph'] and not budget['includesNestedIrqTime']
    assert budget['completedSlotBound']['maximumCompletedSlots']==1
    own=budget['bodyUpperCyclesByAssumedMaxGroup']['1']+10
    assert own==12906 and tail['max_cycles']==115<128
    assert tail['fixed']==[['0x2bed6',3000],['0x2c00a',61000]]
    prefix=irq['17']['pendingAdvanceGate']['entryBeforeGateUpperCycles']+10
    assert prefix==400 and mask['states']==107656
    m=mask['cumulativeForeground']['maxForegroundClocksByOpenInstructionCount'][0]+2*6
    assert m==1006
    def cost(n):
        info=irq[str(n)]
        assert info['unresolvedOwnCpuCycles']==0
        return info['ownCpuBodyCycles']+10
    a,b,over,rx,tx=map(cost,(21,22,23,25,26))
    assert (a,b,over,rx,tx)==(262,1567,87,86,90)
    # D's broad regular B case (not the one-ack refinement).
    light,heavy=690,1402
    assert max(a,heavy,over,rx,tx)+m+4<=2500
    short=2500+prefix+4
    # Busy prefix, from Timer1 selection. Carry-in included, no foreground.
    h=H-2500
    amount=1+ceil(h,4096)
    assert amount<=32
    rows=dict(t1=own,a=(1+3+ceil(h,36*64-48))*a,
              b=(amount-1)*light+heavy,ovf=(1+ceil(h,16384))*over,
              rx=(3+ceil(h,WIRE))*rx,tx=(3+ceil(h,WIRE))*tx)
    assert sum(rows.values())==38936<h and H+160<61000
    print('prefix',rows,sum(rows.values()),'H',H,'short',short)
    return short


def check_remaining():
    # r = nominal TOP + 1. Samples around all three split/clamp boundaries.
    # An upper bound on the final overshoot must not be added per split.
    for r,phase,lead,correction in product(
            (1,129,161,513,1001,3000,3001,32769,65279,65280,65281,640000001+H),
            (0,1,H-1,H),(128,160),(0,1,128,513,3001,32768,65279,70000)):
        first=r-1 if r-1<65280 else 32768
        if correction:first=min(first,correction)
        top=max(first,phase+lead)
        left=max(0,r-1-top)
        if left:
            assert left<r and r-left==top+1>=129
        else:
            assert r<=top+1<=r+H+160
    # With a sticky compare the actual source returns the entire r.
    # A previous flag must thus be ruled out independently of this debit.
    assert 115<128 and H+160<65536


def envelope():
    # B v1_flow geometry, signed directions immaterial for the gap.
    sides=(80,79,79,62,62,63,79,79,80,63,62,62)
    bridges=(154,153,154,153,154)*3
    rows=[]
    for layer in range(16):
        if layer:rows.append((bridges[layer-1],False))
        rows.extend((n,True) for n in sides)
    xy=[i for i,(_,deposit) in enumerate(rows) if deposit]
    assert len(xy)==192
    # No three consecutive zero deposit amounts even with downward errors.
    assert 3*(.433-2**-21)>1
    cases=[]
    for i,j in enumerate(xy):
        for k in xy[i+1:i+4]:
            n=sum(s for s,_ in rows[j:k])
            z=sum(not deposit for _,deposit in rows[j:k])
            cases.append((n,k-j,z))
    assert tuple(map(max,zip(*cases)))==(375,4,1)
    # Inside a single XY line at most 80 slots. Across lines charge one
    # arm per interval, plus at most four stationary activations and one
    # retry for the first Z slot. Last booking and E response counted once.
    assert max(sides)<=80 and ceil(32000000,2*31250)==512
    extra=375*(2*H+161)+4*(1001+H+160)+(513+H+160)+H+19585
    assert extra==32215277
    print('clocks above sum of requested periods',extra)
    for r in (64,256,512):
        bound=extra+10*ceil(32000000,r)+365*ceil(16000000,r)
        print('interior root floor',r,'ticks',bound,'seconds',bound/16000000)


def traces(args,short):
    p,q=map(six.files,(args.pilot,args.native))
    for files in (p,q):six.digest(files)
    summaries=[]
    for name in six.PROFILES:
        raw=p[name].read_bytes()
        assert not p[name].samefile(q[name]) and raw==q[name].read_bytes()
        d=json.loads(raw)
        assert d['focus']==name
        rows=d['rows']['17']
        def row(t):
            i=bisect_right(rows,[t,float('inf')])-1
            assert rows[i][1]<=t<rows[i][2]
            return i
        start=row(d['book'][0][0])
        last=row(d['retired'][-1][0])
        assert 0<start<last
        # Check entry condition even before the first positive deposit.
        for (f,_,end),(g,s,e) in pairwise(rows[:last+1]):
            assert end<g<=s<e<=g+H and s-g<=2500 and g-f>s-g+404
        pairs=list(pairwise(rows[start-1:last+1]))
        info=(len(pairs),sum(b[0]-a[0]<=short for a,b in pairs),
              min(b[0]-a[0]-(b[1]-b[0]+404) for a,b in pairs),
              min(b[0]-a[2] for a,b in pairs),
              max(b[1]-b[0] for _,b in pairs),max(b[2]-b[0] for _,b in pairs))
        print(name,*info)
        summaries.append(info)
    total=tuple(fn(col) for fn,col in zip((sum,sum,min,min,max,max),zip(*summaries),strict=True))
    print('all',*total,'releaseProof=False')
    assert total==(111763,3192,528,17,488,5328)


if __name__=='__main__':
    if not __debug__:raise SystemExit('Assertions required')
    parser=ArgumentParser()
    for name in ('arduino','native_zip','pilot','native'):parser.add_argument(name,type=Path)
    args=parser.parse_args()
    short=demand(args)
    check_remaining()
    envelope()
    traces(args,short)
