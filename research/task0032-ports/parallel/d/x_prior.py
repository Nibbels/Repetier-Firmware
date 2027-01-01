"""Earlier Timer1 entries before an interrupted controller. See x_prior.md."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile

import networkx as nx
from parallel.d import (wrap_graph, recheck, x_pair, x_required, x_services,
                        x_topology)


def earlier(period,following,first,masked):
    """Bounds in foreground clocks only. Requires intact CTC history."""
    if not 1<=period<=65536 or not 1<=following<=65536 or min(first,masked)<=0:
        raise ValueError('unsupported timer bounds')
    flag=period+4
    one=flag+masked
    sticky=one+masked
    clamped=sticky+160+4
    regular=flag+following+4-first+masked
    return dict(one=one,two=max(sticky,clamped,regular),
                sticky=sticky,clamped=clamped,nominal=regular)


def costs(pair,fg,regular,tx):
    w=pair['work']
    srv=pair['services']
    x,r,a=w['withX'],regular,srv['compa']['minimum']
    base=min(w['productive'].values())
    rows={}
    for name,p,first,second,serviced,writes in (
            ('regularA',5693,r,0,1,0),
            ('regularTx',5693,r,0,0,9),
            ('oneX',5693,x,0,0,0),
            ('oneXATx',5693,x,0,1,2),
            ('two',3001,x,r,0,0),
            ('twoX',3001,x,x,0,0)):
        deadlines=earlier(p,3001,first,fg)
        floor=deadlines['two' if second else 'one']+1
        extra=first+second+serviced*a+writes*tx
        work=base+extra
        minima=[x_required.required(16,i,640,work,srv['rxPublish'],srv['pwmMin'])
                for i in (2,1,0)]
        rows[name]=dict(period=p,first=first,second=second,a=serviced,tx=writes,
                        by=deadlines,extra=extra,minimum=[max(floor,m) for m in minima],
                        phaseAt6704=x_pair.wire(6704,work,srv['rxPublish'],srv['pwmMin']))
    return rows


def linked(z,n,source,commit,pair):
    _,(ctx,mask,irq)=wrap_graph.source_tools(source)
    row=mask['inventory'](z,recheck.BOARD,ctx['fg'],irq,price_eeprom=True)
    priced=row.pop('eepromAdmission')
    assert json.loads(json.dumps(row))==recheck.evidence(z,commit)[2]
    assert not row['changedReturnIContexts'] and not row['unresolvedContexts']
    assert row['maskedCalleesAllClosed'] and priced['extraPerVisit']==4
    fg=priced['largestClosedLocalCycles']+2*priced['maxInFlightInstructionCycles']
    vectors,_=x_topology.capture(irq,z,n)
    g,masked,edge,ins=vectors[17]
    pc=int(pair['labels']['0xe7a0'],16)
    last,=(u for u in g if u[0]==pc+8)
    root,end=next(iter(g)),next(u for u in g if not g[u])
    assert last not in masked and ins[pc+8][1]=='cli' and ins[end[0]][1]=='reti'
    regular=x_services.minimum(g,root,last,edge,ins)+x_services.minimum(
        g,last,end,edge,ins)-8-5
    g,blocked,price,ins=vectors[26]
    assert set(g)==blocked
    root,end=next(iter(g)),next(u for u in g if not g[u])
    assert all(len(g[u])==2 for u in g if ins[u[0]][1].startswith('br'))
    write,=(u[0] for u in g if ins[u[0]][1]=='sts'
            and x_services.args(ins,u[0])[0]=='0x00c6')
    times=sorted(t for path,t in x_services.paths(g,root,end,price) if write in path)
    assert times and max(times)<=pair['services']['tx']
    return dict(priced=priced,masked=fg,regular=regular,writes=times,
                rows=costs(pair,fg,regular,min(times)))


def run(number,source,report,arduino,native):
    raw=Path(report).read_bytes()
    if sha256(raw).hexdigest()!=x_required.PAIRS[number]:
        raise ValueError('wrong x_pair report')
    pair=json.loads(raw)
    commit,pins=x_pair.INPUTS[number]
    assert pair['sha']==commit
    for f,pin in zip((arduino,native),pins,strict=True):
        if sha256(Path(f).read_bytes()).hexdigest()!=pin:
            raise ValueError('wrong archive')
    with ZipFile(arduino) as z, ZipFile(native) as n:
        result=linked(z,n,Path(source).resolve(),commit,pair)
    return dict(sha=commit,conditional=True,releaseProof=False,runHistory=False,**result)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=6:
        raise SystemExit(__doc__)
    print(json.dumps(run(*sys.argv[1:]),sort_keys=True))
