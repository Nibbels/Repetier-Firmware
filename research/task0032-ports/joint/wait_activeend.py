"""Outstanding RX at the last byte end. No per-byte service deadline assumed."""
from fractions import Fraction
from functools import partial
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_activequota as other, wait_activehead as head

PRICE = 400
ARM = other.ARM


def foreground(root,archive):
    src = root/'tools/task0034'
    sys.path[:0] = [str(src),str(root/'tools/task0032')]
    irq = runpy.run_path(str(src/'irq-mask-cfg.py'))
    mask = runpy.run_path(str(src/'foreground-irq-masks.py'))
    ctx = runpy.run_path(str(src/'contextual-stack-diagnostic.py'))
    image = other.steady.Image(archive)
    assert image.name=='2995' and image.z is not None
    original = mask['cumulative']
    for path,pin in ((src/'foreground-irq-masks.py','d40fd8c8b42a215401414b61244a928138c6c1746a9852831e8b8b7d4b73b3a4'),
                     (Path(original.__code__.co_filename),'29cda701a846a2fa78bbd4e58cfd80a08f5d732ea80f7c4fa349b7d8799cdad7')):
        assert sha256(path.read_bytes()).hexdigest()==pin
    def augmented(ins,contexts,cost,closed,*,sites):
        # Reprice every EEPROM access and every OCR rearm, including inside
        # closed callees, preserving the original graph and return edges.
        marked = ins.copy()
        changed = {}
        for pc in sites|{ARM}:
            w,op,arg = ins[pc]
            assert op in ('out','sbi','cbi','sts')
            token = f'price-{pc}'
            changed[token] = cost(op)+(PRICE+231 if pc==ARM else 4)
            marked[pc] = (w,token,arg)
        def unit(op):
            return changed[op] if op in changed else cost(op)
        charged = {}
        for k in closed:
            row = contexts[k]
            g = row['graph']
            elapsed = {}
            for u in nx.topological_sort(g):
                sub = charged[row['calls'][u]] if u in row['calls'] else 0
                t = unit(marked[u[0][0]][1])+sub
                elapsed[u] = t+max((elapsed[v] for v in g.pred[u]),default=0)
            charged[k] = max(elapsed.values())
            assert charged[k]>=closed[k]
        result = original(marked,contexts,unit,charged,limit=32)
        found.append(result)
        return original(ins,contexts,cost,closed)
    found = []
    analyze = mask['analyze']
    def capture(ins,labels,contexts,cost,terminal,heater,sites):
        assert sites and ARM not in sites and other.steady.op(ins,ARM)==('sts','0x006e, r19')
        with patch.dict(analyze.__globals__,cumulative=partial(augmented,sites=sites)):
            return analyze(ins,labels,contexts,cost,terminal,heater,sites)
    with image.z,patch.dict(mask['inventory'].__globals__,analyze=capture):
        raw = mask['inventory'](image,other.steady.BOARD,ctx['fg'],irq,price_eeprom=True)
    assert raw['eepromAdmission']['continuousForegroundHeaterResponseCycles']==1000
    table, = found
    assert raw['cumulativeForeground']['states']==table['states']
    return table


def potential(table):
    # Cut into blocks with exactly 32 open instructions and one suffix.
    row = table['maxForegroundClocksByOpenInstructionCount']
    if (len(row)!=33 or min(row)<0 or any(a>b for a,b in zip(row,row[1:]))
            or row[-1]>32*PRICE):
        raise ValueError('Unbounded foreground cost')
    return max(t-PRICE*n for n,t in enumerate(row))


def duration(fixed,start,rx):
    """Bound a completed path from an affine majorant, then use integer quotas."""
    # ceil(b/32) <= (b+31)/32 gives <=593b+510 for B.
    assert other.LIGHT==576 and other.HEAVY==1102
    assert 32*576+526<=32*593 and 31*526<=32*510
    assert other.COST==(231,839,85,82) and other.BASE==(1,2,2,4)
    coeff = (231+start,593+start,85+start,82+start)
    slope = sum(Fraction(c,p) for c,p in zip(coeff,other.PERIOD,strict=True))
    intercept = fixed+510+sum(c*b for c,b in zip(coeff,other.BASE,strict=True))
    if rx is not None:
        slope -= Fraction(coeff[-1],other.PERIOD[-1])
        intercept += (rx-other.BASE[-1])*coeff[-1]
    if slope>=1:
        raise ValueError('No affine upper bound')
    t = initial = int(intercept/(1-slope))
    while True:
        counts,cost = other.quota(t)
        if rx is not None:
            counts = (*counts[:3],rx)
            cost = (*cost[:3],82*rx)
        u = fixed+sum(cost)+start*sum(counts)
        assert u<=t
        if u==t:
            return dict(initial=initial,ticks=t)
        t = u


def budget(table,full):
    base = potential(table)
    assert base==1940 and full==13628 and PRICE*3>=4*head.charge.RATE
    # From selection in the foreground to the next foreground boundary.
    # Only one Timer1, and 63 queued bytes and one empty TX at most.
    carry = duration(full+64*84,0,None)
    assert carry['ticks']>=1567
    # At most two older unread bytes ahead of the one closing the packet.
    # s>=4 per Timer1. Their 226*s is covered by the saved 300*s in FG.
    pending = duration(base,PRICE,2)
    return dict(carry=carry,pending=pending,afterEnd=1+carry['ticks']+1000+pending['ticks'])


def combine(rows,timer,lag):
    # firstBy depends only on the prefix BEFORE the first byte end.
    result = []
    for r,price in zip(rows,timer,strict=True):
        first = head.close(r,price)['firstBy']
        t = first+21*640+lag
        ms = head.packet.millis(t)
        if ms>200:
            raise ValueError('Partial frame can no longer be excluded')
        result.append(dict(firstBy=first,ageTicks=t,ms=ms))
    return result


def run(root,archive):
    if not __debug__:
        raise ValueError('Enable assertions')
    from joint import wait_activeamort as work
    table = foreground(root,archive)
    time = budget(table,work.FULL)
    info = head.reader(root,archive)
    rows = head.parts(info)
    prices = [work.FULL*r['calls'] for r in rows[:2]]+[work.bound(rows[-1]['calls'])]
    assert work.MINIMUM>=head.MIN_TIMER and prices[-1]==2186687
    return dict(archive=head.block.fault.m.ARCHIVE,foreground=table,limit=time,
                profile=combine(rows,prices,time['afterEnd']),conditional=True,
                physicalAcceptance=False,runHistory=False,unconditionalPairReduction=0,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
