"""X44. Forced UART service during the productive Timer1 before a Z wait."""
from itertools import product
from pathlib import Path
from unittest.mock import patch
import json
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_age as age, wait_clamp as clamp, wait_shifts as wire

line,pair = age.line,age.pair
D,F = 180,wire.F
MIN_IRQ = 61
LATE = 8


def forced(openings,frame=F,tx=False):
    """Minimum service before at least one late opportunity goes unused."""
    if type(frame) is not int or frame<1 or type(tx) is not bool:
        raise ValueError('Bad maximum inter-byte time or sender mode')
    if not openings or any(type(t) is not int or t<0 for t in openings) or \
       any(a>=b for a,b in zip(openings,openings[1:])):
        raise ValueError('Need ordered, distinct selection times')
    # The first compare after the new OCIE0A enable must be visible too.
    # Measure in own time. Extra work before the arm delays BOTH endpoints.
    after = max(2*frame,581+3*64,640)
    n = sum(t>after for t in openings)
    if n<LATE:
        raise ValueError('Insufficient late opportunities')
    cost = D+2*wire.RX+int(tx)*wire.TX
    assert LATE*MIN_IRQ>cost
    return cost


def wire_span():
    n = len(line.prior.packet.QUEUED)//3
    assert (F,n,wire.RX,wire.TX)==(640,22,82,74)
    # j counts N21 bytes before the endangered five-byte window.
    # In the adjacent case, all byte ends from first N20 through r
    # are on one uninterrupted grid, even when j is nonzero.
    grids = [(s+x-(j+n-1)*F,s+x) for s,x,j in product(wire.S,wire.X,range(n))]
    return max(a for a,b in grids),min(b for a,b in grids),len(grids)


def admission(name,own,b,level,service):
    """Intersect the necessary Z credit and the measured final TCNT1 clamp."""
    if name not in age.CASES or any(type(v) is not int or v<0 for v in (own,b,level,service)) or level>15:
        raise ValueError('Invalid productive timing')
    k = age.CASES[name][3]
    earliest = b+clamp.M16-clamp.c.window(level)
    latest = line.MATCH[k]-clamp.c.last_top(own+service)-1
    return earliest,latest,earliest-latest


def trace(cpu):
    d = cpu.selection
    assert cpu.samples==[581,d+133] and cpu.cy==cpu.phase+91
    # Drop the vector JMP, body and RETI of the nested direction change.
    # The resumed instruction belongs to Timer1, including its boundary.
    raw = cpu.trace[:-1]
    assert [p for p,t,f in raw if t==d+D]==[cpu.resume]
    assert [p for p,t,f in raw if t==d+5]==[4*21]
    own = [(p,t-D*(t>d),f) for p,t,f in raw if t<d or t>=d+D]
    assert all(a[1]<b[1] for a,b in zip(own,own[1:]))
    sample = cpu.phase-D
    assert [(p,t) for p,t,f in own if p==0xe8fe]==[(0xe8fe,sample+1)]
    points = list(line.prior.ack.eligible(cpu.img,own))
    assert d in points and points[-1]<sample and len(points)==188
    assert points[-LATE]>1280
    return sample,points


def evaluate(root,inputs):
    images = []
    class Record(line.Productive):
        def vector(self,v):
            super().vector(v)
            assert v==17
            images.append(trace(self))
    with patch.object(line,'Productive',Record):
        data = age.evaluate(root,inputs)
    assert len(images)==data['cases']==16
    _,img,ins,irq,_ = inputs
    assert img.code[0xe8fa][:3]==(4,'lds',('r24','0x0084'))
    low = [line.prior.ack.shortest(img,v,irq['target']) for v in (21,22,23,25,26)]
    assert min(low)>=MIN_IRQ
    window = clamp.bounds()
    assert window['matches']==[line.MATCH[15],line.MATCH[16]]
    begin,end,count = wire_span()
    assert (begin,end,count)==(-13894,-488,2816)
    rows = []
    for (name,left,delta),(sample,points) in zip(product(age.CASES,(0,1),(0,10)),images,strict=True):
        expected = data['rows'][name+str(left)][int(bool(delta))]
        b = expected['age']
        level = age.stamps(name)[1]&15
        assert sample+91==expected['own']
        start,finish,base = admission(name,sample,b,level,D)
        assert finish==expected['origin'] and -base==expected['gap']+1
        assert begin<start<=finish and line.MATCH[age.CASES[name][3]]+2*F<end
        extra = []
        for tx in (False,True):
            service = forced(points,tx=tx)
            a,t,m = admission(name,sample,b,level,service)
            assert a==start and m>0
            extra.append(m)
        rows.append(dict(history=name,left=left,long=bool(delta),ownProbe=sample,
                         last=points[-1],late=points[-LATE],available=-base,earliest=start,
                         latest=finish,missing=extra))
    assert min(r['late'] for r in rows)>2*F
    assert max(r['available'] for r in rows)==116
    assert [min(r['missing'][i] for r in rows) for i in range(2)]==[48,122]
    return dict(rows=rows,grid=(begin,end,count),minimum=low,openings=188,
                charged=[D+2*wire.RX,D+2*wire.RX+wire.TX])


def check(root,*paths,jobs=4):
    if not __debug__:
        raise ValueError('Active assertions required')
    assert age.targets()==-322
    sources = line.activation.owners.check(root)
    rows = pair.collect(root,*paths,jobs=jobs,evaluate=evaluate)
    assert len(rows)==len(pair.ORDER) and all(v==rows[0] for v in rows)
    per,pcs = rows[0]
    assert {0xe8fa,0xe8fe,0x2edac,0x2d65e,0x3121c,0xecda}<=set(pcs)
    return dict(source=sources['source'],builds=list(pair.ORDER),perImage=per,
                distinctFetchedAddresses=len(pcs),conditional=True,preparedTargets=True,
                runHistory=False,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
