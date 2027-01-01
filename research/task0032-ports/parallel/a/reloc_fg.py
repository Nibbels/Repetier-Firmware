"""X44 #3006/#1442. Exclusive controller work and D's conditional N58 cut.
Run after reloc_bound and reloc_service. Arguments: pilot data, native data,
D's x_required.py at c2775f75, 3006.zip, 1442.zip. No new firmware execution.
"""
from argparse import ArgumentParser
from bisect import bisect_left as left
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import runpy
from struct import unpack_from
from zipfile import ZipFile

import grant_bound as grant
import reloc_age as old
from reloc_bound import normalize

PIN='61ffdd784f23fb3f34abb65230dc2b04c8f3db5a0e649736a3f6bf34abb06fb7'


def image(path,pin):
    with ZipFile(path) as z:
        elf=z.read('RF2000-X44/build/Repetier.ino.elf')
    assert sha256(elf).hexdigest()==pin
    offset=unpack_from('<I',elf,28)[0]
    kind,start,va,pa,count=unpack_from('<IIIII',elf,offset)
    assert (kind,va,pa,count)==(1,0,0,247704)
    code=elf[start:start+count]
    # Channel 0, duty positive, r1 zero: 13 PUSH, 2 IN, CPI, untaken
    # BRCC, MOVW, 2 MOV, CPSE, RJMP, LDI, skip LDI via CPSE, IN SREG.
    assert code[0x2bc56:0x2bc82].hex()==('9f92af92bf92cf92df92ef92ff920f931f93cf93df931f921f92'
                                        'cdb7deb7823050f47a01b62e182f611113c0')
    assert code[0x2bca8:0x2bcb2].hex()=='02e0811104e0afb6f894'
    assert 13*2+2+1+1+3+1+2+1+2+1==40
    # Port writes record the PC after SBI and CBI.
    assert code[0x37022:0x37024].hex()=='889a' and code[0x37324:0x37326].hex()=='8898'


def budget(file):
    # C's no-extra-work ACK58 floor, including all RX due before TX.
    assert sha256(file.read_bytes()).hexdigest()==PIN
    required=runpy.run_path(str(file))['required']
    t=next(i for i in range(1,6400) if i>=1900+82*((i-1)//640))
    assert t==2146
    rows={}
    for g in range(65,71):
        limit=max((88-g)*640-t-42,(68-g)*640,0)
        n=(limit+639)//640
        need=[]
        for remaining in (2,1,0):
            need.append(max(required(k,remaining,min(640,limit-(k-1)*640),901,82,232)
                            for k in range(remaining+1,n+1)))
        rows[g]=(limit,n,need)
    assert rows[67]==(11252,18,[7377,7935,8493])
    assert [rows[g][2][0] for g in rows]==[8493,7935,7377,6819,6261,5935]
    print('conditional',rows,flush=True)
    return rows


def analyze(d,raw):
    old.audit(d,*old.batches(d))
    obs={r[0]:r for r in raw}
    assert len(raw)==len(obs)
    irq=d['rows']
    starts={k:[r[1] for r in v] for k,v in irq.items()}
    xedges=[p for p in d['pulses'] if p[1]==0]
    x=[p[0] for p in xedges]
    assert x==sorted(set(x))
    out=[]
    for i,_ in enumerate(d['grants']):
        r,n=d['controllers'][i]
        offer=d['offers'][2*i][0]
        cli=d['temperatures'][2*i][0]
        assert r<offer<cli
        subset={}
        for k,events in irq.items():
            ix=left(starts[k],r)
            assert ix==0 or events[ix-1][-1]<=r
            subset[k]=events[ix:left(starts[k],cli)]
            assert all(r<v[1]<v[-1]<=cli for v in subset[k])
        parts=list(grant.partition(subset,r,cli))
        cost=Counter()
        for a,b,v in parts:
            cost[v]+=b-a
        F=cost[0]
        # Independent union method. A nested service must be completely
        # inside an outer Timer1. Subtract the union from elapsed time.
        total=0
        until=r
        for a,b in sorted((v[1],v[-1]) for events in subset.values() for v in events):
            if a<until:
                assert b<=until
            else:
                total+=b-a
                until=b
        assert F==cli-r-total and sum(cost.values())==cli-r
        assert sum(b-max(a,offer) for a,b,v in parts if not v and b>offer)==40
        # A T1 returning immediately at CLI could be the interrupt under
        # examination. Never include it in earlier work W.
        earlier=[]
        prices=[]
        for _,s,e in subset['17']:
            if e==cli:continue
            own=sum(b-a for a,b,v in parts if v==17 and s<=a<e)
            earlier.append(own)
            pulses=xedges[left(x,s):left(x,e)]
            if pulses:
                assert [p[3:5] for p in pulses]==[[True,0x37024],[False,0x37326]]
                assert own>=680
                prices.append(own)
        earlyTX=[v for v in d['txSelections'] if r<v[0]<cli and v[1]==0x2c07a]
        cut=[v for v in earlyTX if any(s<v[0]<e==cli for _,s,e in subset['17'])]
        row=dict(f=F,n=n,r=r,cli=cli,index=i+1,command=left(d['commands'],r),
                 X=prices,T1=sum(earlier),cut=len(cut),cost=dict(cost))
        if r in obs:
            _,queued,control,points,at=obs[r]
            assert at[0]==cli and queued==n and points==sorted(set(points))
            cost2,slots=grant.project(subset,r,cli,points)
            assert cost2==cost and slots==sorted(set(slots))
            # Up to nine TX writes: cover arbitrary closed 640-cycle
            # windows, in addition to an initial 640 clocks for free.
            missed=grant.missed([p for p in slots if p>640],9)
            assert min(missed)==missed[-1]
            row.update(slots=len(slots),miss=missed[-1],control=control)
        out.append(row)
    return out


def describe(rows):
    observed=[x for x in rows if 'miss' in x]
    w=[p for x in rows for p in x['X']]
    return dict(pairs=len(rows),F=dict(Counter(x['f'] for x in rows)),
                earlierX=sum(bool(x['X']) for x in rows),edgeCount=len(w),leastX=min(w),
                with680=sum(x['f']+680*bool(x['X'])>=7377 for x in rows),
                withT1=sum(x['f']+x['T1']>=7377 for x in rows),
                open=len(observed),slots=min(x['slots'] for x in observed),
                miss=min(x['miss'] for x in observed),
                few=min(x['f']+61*(x['miss']-9) for x in observed),
                cut=sum(x['cut'] for x in rows))


def join(data,limits):
    stats=describe(data)
    assert stats['pairs']==402 and not stats['cut'] and stats['open']==384
    assert stats['F']=={6690:1,6698:211,6702:6,6704:116,6708:4,6710:58,6734:6}
    assert (stats['earlierX'],stats['edgeCount'],stats['with680'],stats['withT1'])==(163,991,162,350)
    assert (stats['slots'],stats['miss'],stats['few'])==(4157,132,14193)
    low,=[x for x in data if x['f']<6697]
    n58,=[x for x in data if x['command']==51]
    assert (low['focus'],low['index'],low['X'],low['n'])==('pause',31,[2260],0)
    assert (n58['focus'],n58['r'],n58['f'],n58['n'],n58['X'])==('aligned',156066079,6704,15,[])
    assert all(x['index']<=3 for x in data if 'slots' not in x)
    assert Counter((x['n'],x.get('control')) for x in data)=={
        (0,None):18,(0,152):381,(1,184):1,(2,184):1,(15,184):1}
    print('all',json.dumps(stats,sort_keys=True))
    for k,item in [('low',low),('N58',n58)]:print(k,json.dumps(item,sort_keys=True))
    # Conditional on C's 84 bytes after ACK58, at most 15 total in
    # the ring and two in hardware. No assumption of an earlier X.
    last,_,(need,one,none)=limits[67]
    cost=10*74
    floor=need-cost
    missed=9+(last-floor+60)//61
    assert (floor,missed)==(6637,85)
    assert floor+cost==need and floor+61*(missed-9)>=last
    assert floor-1+cost<need and floor+61*(missed-10)<last
    for ring in range(16):
        g=min(70,84-ring-2)
        assert floor+(cost if ring>=14 else 0)>=limits[g][2][0]
    assert 6690+680<need==6697+680 and 6690+801>=need
    assert 6690+cost+680>=one and 6690+cost+2*680>=none
    print('threshold',floor,missed,'omissions',stats['miss']-missed,'releaseProof=False')


def run(a):
    image(a.arduino,'b324bad2661b31782bf024d73192efb81e17c0f8624a6db87d28c78119c7ffcb')
    image(a.native_zip,'5c704fa8b53112f81477370478699d13b00dca715f2a490010f562a0a8ae2297')
    limits=budget(a.x_required)
    first,second=[old.six.files(root) for root in (a.pilot,a.native)]
    old.six.digest(first)
    old.six.digest(second)
    assert not a.pilot.samefile(a.native)
    allrows=[]
    for name in old.six.PROFILES:
        def read(k):
            raw=first[k].read_bytes()
            assert raw==second[k].read_bytes()
            return json.loads(raw)
        d=read(name)
        assert d['focus']==name
        points=read(name+'.open')
        if name=='aligned':
            ref=grant.measure(normalize(d),points)
            assert (ref['own'],ref['remaining'],ref['open'],ref['first'])==(6704,4,4163,39)
        rows=analyze(d,points)
        print(name,json.dumps(describe(rows),sort_keys=True),flush=True)
        allrows.extend(dict(x,focus=name) for x in rows)
    join(allrows,limits)
    if a.events:a.events.write_text(json.dumps(allrows))


if __name__=='__main__':
    if not __debug__:raise SystemExit('active assertions required')
    arg=ArgumentParser(description=__doc__)
    for key in ('pilot','native','x_required','arduino','native_zip'):arg.add_argument(key,type=Path)
    arg.add_argument('--events',type=Path)
    run(arg.parse_args())
