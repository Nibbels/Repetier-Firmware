"""X44 #2995. Bound wait by the LAST initial full sample, allowing zero roots."""
from collections import Counter
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_activeamort as work, wait_activeend as finish

head = finish.head
FIRST = (0x815e,0x6dc0,0x6dc2,0x6dc4,0x6dc6,0x6dc8,0x6dca,0x6dcc,0x6dce,0x6dd0)
LOAD = (0x2a05a,0x2a05e,0x2a062,0x2a066,0x2a068,0x2a06a)
DIRECT = (*LOAD,0x2a06e,0x2a070)
SPANS = ((0x815e,0x8162),(0x6dc0,0x6dda),(0x7a38,0x7a40),(0x2a05a,0x2a0cc))


def check_paths(ins,g,c):
    for p,q in zip(FIRST+DIRECT,(FIRST+DIRECT)[1:]):
        if q!=(c.get(p)) and q not in g[p]:
            raise ValueError(f'Bad reader path at {p:#x}')
    assert g[0x2a070]=={0x2a092} and g[0x2a06e]=={0x2a070,0x2a072}
    assert g[0x2a05e]=={0x2a060,0x2a062} and g[0x2a060]=={0x2a0cc}
    # All instructions across the compressed run keep I enabled. The
    # only indirect store addresses a byte of the intact TX object.
    ops = Counter(ins[p][1] for a,b in SPANS for p in ins if a<=p<=b)
    assert not ops.keys()-set(('call jmp push movw lpm adiw and breq rjmp pop ret '
                               'ldi lds cpse subi andi in sbrs sbc brne sts sbci st '
                               'sbrc cp ori').split()),ops
    assert ops['st']==1
    assert {p for a,b in SPANS for p in ins if a<=p<=b and ins[p][1]=='sts'}=={
        0x2a08c,0x2a09e,0x2a0ae,0x2a0b2,0x2a0c8}
    return sum(ops.values())


def span(d):
    """Previous publications before a full sample. Count TX-bearing positions once."""
    if type(d) is not int or not 0<=d<=5:
        raise ValueError('Bad prefix')
    return max(7*(q+1)+q for q in range(d+1))


def cases(info):
    step = head.spin()
    assert step['busyCalls']+1+step['readyCalls']==7
    reader = info['profile'][-1][1]
    direct = len(DIRECT)+info['suffix']
    full = info['prefix']+info['success']+info['stale']+info['suffix']+2+6
    frame = reader+info['wrapper']
    assert (frame,direct,full)==(117,28,46)
    # First row: no full sample. Then last full write 1 through 6.
    return [frame+6*direct]+[frame-len(FIRST)+span(d)+full-len(LOAD)+(5-d)*direct
                              for d in range(6)]


def price(table,n,slots=40):
    """No root, speed or step-count lower bound. Charge rearming inside Timer1."""
    if (type(n) is not int or n<0 or type(slots) is not int or not 1<=slots<=40
            or set(table)!={'active','null'}):
        raise ValueError('Bad queue or call count')
    for paths in table.values():
        for tag,cost in paths.items():
            lim = 6157+3780*bool(tag&work.INIT)+781*bool(tag&work.SCALE)
            if not 0<cost<=lim:
                raise ValueError(('Timer1 tag price',tag,cost))
    m = 2*slots
    return (6157+2*231)*n+3780*min(m,n)+781*min(m+1,n)


def run(root,archive,sketch=None):
    if not __debug__:
        raise ValueError('Enable assertions')
    with patch.object(head.block.fault,'check_graph',lambda *args:args):
        ins,_,g,_,c = head.block.fault.prepare(archive,root)
    words = check_paths(ins,g,c)
    info = head.reader(root,archive)
    rows = head.parts(info)
    limits = cases(info)
    assert limits==[285,294,274,254,234,214,194]
    calls = max(limits)
    timer = work.run(root,archive,sketch)
    assert timer['xArmMax']==2 and timer['minimum']>=head.MIN_TIMER
    total = price(timer['own'],calls)
    assert total==2311647
    # Keep ALL old foreground charges, including the spin loops.
    fixed = rows[-1]['fixed']
    assert fixed==14925
    late = finish.budget(finish.foreground(root,archive),timer['full'])['afterEnd']
    profile = finish.combine(rows,[4*timer['full'],61*timer['full'],total],late)
    return dict(archive=timer['archive'],instructions=words,limits=limits,timer=total,
                fixed=fixed,afterEnd=late,profile=profile,conditional=True,runHistory=False,
                unconditionalPairReduction=0,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
