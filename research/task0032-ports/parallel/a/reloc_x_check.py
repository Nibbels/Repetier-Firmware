"""Audit two linked ack/N138 sweeps against a pinned V1 ack history.
Arguments: objdump, 3006 1442 3007 1443, two sweep folders, original ack file, ack.t5.
Use --prefix only to diagnose incomplete paired runs.
"""
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
from parallel.c import current_capture as cap,current_check as cc
from joint import solo_window as window
import reloc_reg_phase_check as phase
import reloc_tx_credit as credit
from reloc_age import deadline
from reloc_progress_check import audit

R=172094637
LF=172096174
LAST=21245
LATE=64000
PINS=[0x2bcb0,0x2bcb0,0x3543c,0x2c876,0x35440]
BYTES=window.commands('ack')[123]
assert len(BYTES)==19 and BYTES[2:4]==b'\x8a\x00'


def match(q,ref):
    assert q['delay']==640
    t=q['stop']
    for k in ('received','reads','pulses','txevents','grants','bedgrants'):
        assert q[k]==[v for v in ref['bedGrants' if k=='bedgrants' else k] if R<=v[0]<t],k
    for k,v in q['rows'].items():
        assert v==[w for w in ref['rows'][k] if R<=w[1]<t],k
    assert [p[1] for p in q['points'][:2]]==[v[0] for v in ref['temperatures'] if R<v[0]<t]


def verify(q,delay,tx):
    t=q['stop']
    assert q['delay']==delay and R<t<R+30000
    assert not any(q[k] for k in ('eBook','e_edges','retired','commands','published'))
    points=q['points']
    assert [p[0] for p in points]==PINS
    inst=[p[1] for p in points]
    assert R<inst[0]<inst[1]<inst[2]<inst[3]<inst[4]<=t
    assert q['txevents'][:4]==tx
    assert q['txevents'][4:]==[[ts,PINS[0],PINS[0],0,23,23,152,40,5,126] for ts in inst[:2]]
    for i,k in enumerate(('grants','bedgrants')):
        (a,target),=q[k]
        assert a==inst[i]+(308,314)[i]
        assert (target-a//256+10324339//256)&65535 in (12499,12500)
    rows=q['rows']
    assert set(rows)=={'17','21','22','23','25','26'} and not rows['21']
    assert rows['26']==[[R+258,R+258,R+332],[R+897,R+897,R+958]]
    assert len(rows['17'])==3 and rows['17'][0][0]==172097306
    assert len(q['pulses'])==6
    for i,(f,u,v) in enumerate(rows['17']):
        a,b=q['pulses'][2*i:2*i+2]
        assert a[1:]==[0,False,True,0x37024,126] and b[1:]==[0,False,False,0x37326,126]
        assert u<a[0]<b[0]<v
    busy=[]
    for k,events in rows.items():
        prev=R
        for f,u,*mid,v in events:
            assert R<=f<=u<v<=t and prev<=u
            assert len(mid)==(k=='22')
            prev=v
            if k!='17':busy.append((u,v))
    busy.sort()
    assert all(v<=s for (_,v),(s,_) in zip(busy,busy[1:]))
    for _,u,v in rows['17']:
        assert all(e<=u or v<=s or u<s<e<v for s,e in busy)
    union=sorted([(s,e) for s,e in busy if not any(u<s<v for _,u,v in rows['17'])]
                 +[(u,v) for f,u,v in rows['17']])
    # Exclusive foreground cost. Do not double charge a nested interrupt.
    for a,b,w in zip([R]+inst[:-1],inst,[6704,6820,624,234,15],strict=True):
        assert not any(s<b<e for s,e in union)
        assert b-a-sum(e-s for s,e in union if a<=s<b)==w
    prices=[]
    for k,p,f0,first in [('22',4096,172097024,phase.FIRST_B),('23',16384,172101056,phase.FIRST_O)]:
        assert [x[0] for x in rows[k]]==list(range(f0,t,p))
        for f,u,*mid,v in rows[k]:
            n,rem=divmod(f-first,p)
            assert not rem and u+5-f<p
            if k=='22':assert u<mid[0]<v<f+2816 and (n+1)%32
            c=phase.stream.stream.timer_cost(int(k),n+1,False)
            assert v-u<=c
            prices.append((int(k),n+1,f,u,v,c))
    wire=[[LF+delay+i*640,v] for i,v in enumerate(BYTES,1)]
    reads=q['reads'];rx=rows['25']
    assert [x for x in wire if x[0]<=t]==q['received']==[[a,c] for a,b,c in reads]
    for (a,b,c),(f,u,v) in zip(reads,rx,strict=True):
        assert f==a and b==u+33 and v==u+82 and b-a<1280
    for pc,at,pending,count,ctrl,mask in points:
        assert ctrl==152 and mask==6
        assert count==sum(b<=at for a,b,c in reads)
        assert count+pending==sum(a<=at for a,c in wire)
    if t>inst[-1]:assert points[-1][2]>0 and rx[-1][-1]==t
    i=0;pairs=bounded=cut=0;worst=limit=0
    while i<len(rx):
        x,u,v=rx[i];j=i+1
        while j<len(rx) and rx[j][0]<=v:
            v=rx[j][-1];j+=1
        assert j-i<=2 and v-x<1280
        pairs+=j-i-1
        worst=max(worst,v-x)
        if x+1280>=t:
            cut+=1;i=j;continue
        hits=[(k,n,f-x,s-x,e-x,c,e-s) for k,n,f,s,e,c in prices if x<e and f<x+1280]
        rest=v-x-82*(j-i)-sum(min(e,v-x)-max(s,0) for k,n,f,s,e,c,z in hits if s<v-x)
        assert rest>=0 and len({r[0] for r in hits})==len(hits)
        _,bound,marker=phase.stream.price(rest,hits)
        assert v-x<=bound<1280,(delay,x,v-x,bound,hits)
        if marker is not None and len(marker)==4:assert j-i==1 and rx[i][1]-x<=rest
        limit=max(limit,bound);bounded+=1;i=j
    assert bounded+cut==len(rx)-pairs
    return dict(count=len(rx),both=pairs,bounded=bounded,cut=cut,
                after=t-inst[-1],age=max((b-a for a,b,c in reads),default=0),
                reti=max((v-f for f,u,v in rx),default=0),group=worst,bound=limit,
                overlap=sum(b-a>=640 and i+1<len(reads) for i,(a,b,c) in enumerate(reads)),
                tie=sum(b-a==640 and i+1<len(reads) for i,(a,b,c) in enumerate(reads)),
                late=sum(b-a>=640 for a,b,c in reads),
                B=max(u+5-f for f,u,w,v in rows['22']),O=max(u+5-f for f,u,v in rows['23']),
                T1=max(u-f for f,u,v in rows['17']),T1end=max(v-f for f,u,v in rows['17']),
                **{k:v-R for k,v in zip(('first','second','call','wdr','end'),inst,strict=True)})


def controls(q,tx):
    for path in [('delay',),('reads',0,1),('rows','25',0,2),('rows','22',0,0),
                 ('received',0,1),('points',3,0),('pulses',0,1),('txevents',3,3),
                 ('bedgrants',0,0),('points',1,4)]:
        bad=deepcopy(q);obj=bad
        for k in path[:-1]:obj=obj[k]
        obj[path[-1]]+=1
        try:verify(bad,640,tx)
        except AssertionError:continue
        raise AssertionError(path)


def run(dump,oa,on,fa,fn,pa,pn,ack,timer,prefix=False):
    assert sha256(Path(cap.__file__).read_bytes()).hexdigest()==phase.C_PIN
    phase.stream.bind_pair((oa,on),(fa,fn))
    assert cc.verify_map(dump,oa,oa,pa)==cc.verify_map(dump,oa,on,pn)
    assert sha256(ack.read_bytes()).hexdigest()=='bb0ccc85a4268f7fe4c1c1956973f21cb6cf6dccf3bc02f95ad776d3f3abf38d'
    ref=json.loads(ack.read_bytes())
    credit.credit(ref,'ack')
    assert sha256(timer.read_bytes()).hexdigest()=='307784fbad81e6f952c53e1bfc1df09e6a7b1f969dc2f071fad6d737c06cdb83'
    t5=json.loads(timer.read_bytes())
    audit(ref,t5)
    assert ref['controllers'][35]==[R,1]
    tick=ref['rows']['22'][391*101-1][0]
    assert tick==172080640 and ref['timer3']==10324339
    prev=[r for r in t5['renewals'] if r[0]<R][-1]
    assert prev[4]==170602107 and prev[0]<tick
    limits=[deadline(ref['timer3'],ref[key][34]) for key in ('grants','bedGrants')]
    limits.append((prev[4]//256+12496)*256)
    margins=[1<<60]*3
    tx=[x for x in ref['txevents'] if R<=x[0]<=R+935]
    assert len(tx)==4
    a=pa/'delays.jsonl';n=pn/'delays.jsonl'
    assert not a.samefile(n)
    results={};h=sha256()
    with a.open('rb') as aa,n.open('rb') as nn:
        for i in [LATE,*range(LAST+1)]:
            x,y=aa.readline(),nn.readline()
            if prefix and not (x.endswith(b'\n') and y.endswith(b'\n')):break
            assert x==y and x.endswith(b'\n'),i
            h.update(x);q=json.loads(x)
            results[i]=verify(q,i,tx)
            # Bound old permissions through the two writes and through
            # watchdog return, even without crediting its new OCR5A.
            for j,point in enumerate((q['grants'][0][0],q['bedgrants'][0][0],q['stop'])):
                margins[j]=min(margins[j],limits[j]-point)
            assert q['stop']-tick<1597184 and min(margins)>0
            if i==2583:
                assert q['points'][0][1]==172105156
                assert q['rows']['25'][9:11]==[[172105157,172105801,172105883],
                                              [172105797,172105885,172105967]]
                assert q['rows']['22'][2]==[172105216,172105535,172105618,172105799]
            if i==640:
                match(q,ref)
                controls(q,tx)
        if not prefix:assert not aa.read(1) and not nn.read(1)
    assert results[LATE]['end']+R==LF+640+LAST and results[LATE]['count']==0
    assert len(results)>641 and (prefix or len(results)==LAST+2)
    if not prefix:
        assert h.hexdigest()=='2e1b4e7a9c5de278e2f6a15508a4408390ca52383ac35dc188706b3d823fadb7'
        assert margins==[1674260,1681390,1681343]
        assert [sum(v[k] for v in results.values()) for k in ('count','both','bounded','cut','overlap','tie','late')]==[308256,422,286618,21216,177,5,179]
        assert [max(v[k] for v in results.values()) for k in ('age','reti','group','bound','after')]==[677,726,810,1082,0]
    print('prefix',prefix,'pairs incl late control',len(results),'digest',h.hexdigest())
    for k in results[LATE]:
        data=[(v[k],i) for i,v in results.items() if i!=LATE]
        high=max(val for val,_ in data)
        print(k,'min',min(data)[0],'max',high,'first',next(i for v,i in data if v==high),
              'sum',sum(v for v,i in data),'nonzero',sum(v>0 for v,i in data))
    print('bytes',sorted(Counter(v['count'] for v in results.values()).items()))
    print('minimum old heater/bed/Timer5 margins',margins,'max return from flag',R+max(q['end'] for q in results.values())-tick)
    print('negative controls 10 releaseProof=False')


if __name__=='__main__':
    args=sys.argv[1:];prefix='--prefix' in args
    if prefix:args.remove('--prefix')
    if not __debug__ or len(args)!=9:raise SystemExit(__doc__)
    run(*map(Path,args),prefix=prefix)
