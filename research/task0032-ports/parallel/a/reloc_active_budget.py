"""X44. RX arrival conditions without assuming timer order or service progress.
Use previously verified N88 folders PA PN HA HN then N58 folders TA TN.
"""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys
import reloc_stream
from reloc_fan_check import checked_pair

HORIZON=1280
RX=82
A=262
O=85
ACTIVE='598950a0862808e66bae59877ee147acc825b0555d3510019b48c310664bea9c'
THERMAL='c5ef29962838624d67d5258dece629d143dafc47374576b9ce9cc6faae14bcc0'

def groups(p,d):
    r=d['rows']
    t=d['stop']['t']
    assert d['releaseProof'] is False
    timers=[]
    for k in ('21','22','23'):
        for j,(f,s,*_,e) in enumerate(r[k],1):
            if k=='22':
                n=p['b']+j
                assert f==p['port']['b']+4096*(j-1) and e<f+2816
                c=reloc_stream.timer_cost(22,n,n%32==0)
            else:c=A if k=='21' else O
            assert f<=s<e<=t and e-s<=c
            timers.append((f,s,e,c,k))
    rx=r['25']
    assert not p['port']['fifo'] and len(d['reads'])==len(rx)
    assert all(f<=s and s+RX==e for f,s,e in rx)
    assert all(y[0]-x[0]>=640 for x,y in zip(rx,rx[1:]))
    assert all(d['reads'][j][:2]==[f,s+33] for j,(f,s,e) in enumerate(rx))
    exclusive=sorted([(s,e) for f,s,e,c,k in timers]+[(s,e) for f,s,e in rx])
    assert all(b<=c for (a,b),(c,d2) in zip(exclusive,exclusive[1:]))
    j=0
    while j<len(rx):
        x,s,end=rx[j]
        j+=1
        count=1
        if j<len(rx) and rx[j][0]<=end:
            end=rx[j][-1]
            count=2
            j+=1
        assert j==len(rx) or end<rx[j][0]
        tail=x+HORIZON>=t
        if tail:check_tail(d,x,end,count)
        assert end<x+HORIZON
        # Candidate flags include a pending or already running service.
        # No deduction for prior work in the new budget.
        candidates={}
        own=end-x-RX*count
        for f,u,v,c,k in timers:
            if x<v and f<x+HORIZON:
                assert k not in candidates
                candidates[k]=c
                if u<end:
                    assert v<=end
                    own-=v-max(x,u)
        assert own>=0 and end-x<=own+sum(candidates.values())+RX*2
        yield count,x,own,candidates,tail

def check_tail(d,x,end,count):
    # Bound one complete RX group at the recording boundary. The
    # forthcoming B and overflow cannot join the old group. Absence of
    # A beyond the cut is a premise for a retimed history only.
    z=d['stop']
    assert count==1 and end<x+640 and end<=z['t']
    assert min(z['b'],z['o'])>=x+HORIZON
    assert z['b']==d['rows']['22'][-1][0]+4096
    assert z['o']==d['rows']['23'][-1][0]+16384
    assert not z['irq'] and not z['fifo'] and z['timsk0']==5
    assert not d['next'] or d['next'][0][0]>end
    assert all(v[-1]<=x for v in d['rows']['22']+d['rows']['23'] if v[0]<x+HORIZON)

def idle(d):
    assert not any(d[k] for k in ('eBook','e_edges','pulses'))
    assert not d['rows']['21']
    assert all(x['net']==163 and x['timsk0']==5 for x in d['points']+[d['stop']])


def grade(own,candidates,idle_only=False):
    assert set(candidates)<={'21','22','23'} and own>=0
    assert candidates.get('21',0)<=A and candidates.get('23',0)<=O
    if idle_only:assert '21' not in candidates
    b=candidates.get('22',0)
    assert 0<=b<=708
    cap=322 if b<=322 else 536 if b<=536 else 708
    allow_a=not idle_only and (cap<708 or '21' in candidates)
    limit=HORIZON-1-2*RX-O-cap-(A if allow_a else 0)
    return (cap,allow_a),limit,own<=limit

def separation(d,x,u):
    # For B=708 and U>60 the A charge may not fit. Bound the
    # neighbouring services relative to x under each observed order.
    earlier=[]
    later=[]
    for f,s,e in d['rows']['21']:
        if e<=x:earlier.append(x-e)
        else:
            assert f>=x+HORIZON
            later.append(f-x)
    assert earlier and later
    bound=u+2*RX+O+708
    return min(earlier),min(later),min(later)-bound

def controls():
    tested=0
    for quiet,b,limit in [(False,322,446),(False,536,232),(False,708,60),
                          (True,322,708),(True,536,494),(True,708,322)]:
        c={'22':b,'23':O}
        if not quiet:c['21']=A
        assert grade(limit,c,quiet)[1:]==(limit,True)
        assert not grade(limit+1,c,quiet)[2]
        tested+=1
    bad={'rows':{'21':[[0,0,50],[1329,1329,1460]]}}
    for test in (lambda:grade(1,{'21':1},True),lambda:grade(1,{'22':709}),
                 lambda:grade(1,{'21':263}),lambda:grade(1,{'23':86}),
                 lambda:separation(bad,50,220),
                 lambda:separation(bad,49,220)):
        try:test()
        except AssertionError:tested+=1
        else:raise RuntimeError('invalid case passed')
    assert tested==12
    print('negative controls',tested)

def read(a,b,h,name):
    data=checked_pair(a,b,name)
    h.update(data)
    if name.endswith('.jsonl'):return data.splitlines()
    return json.loads(data)

def run(pa,pn,ha,hn,ta,tn):
    controls()
    for kind,a,b,pairs in [
        ('active',pa,pn,[(pa,pn,'position-%02d'%k) for k in (1,10,19)]+[(ha,hn,'heater')]),
        ('thermal',ta,tn,[(ta,tn,'grid'),(ta,tn,'dense')])]:
        h=sha256()
        i=read(a,b,h,'initial.json')
        if kind=='active':
            assert i==json.loads(checked_pair(ha,hn,'initial.json'))
            read(pa,pn,h,'148200000')
        stats=defaultdict(list)
        counts=Counter()
        distances=[]
        seen={}
        for aa,bb,name in pairs:
            for line in read(aa,bb,h,name+'.jsonl'):
                d=json.loads(line)
                start=d['start']
                if start in seen:
                    assert start==146449280 and sha256(line).digest()==seen[start]
                    continue
                seen[start]=sha256(line).digest()
                if kind=='thermal':idle(d)
                for size,x,u,c,tail in groups(i,d):
                    counts['bytes']+=size
                    counts['pairs']+=size-1
                    if tail:counts['tail']+=1
                    if not grade(u,c)[2]:counts['short_or_plain_with_A_over']+=1
                    extra=grade(u,{**c,'21':A})
                    if not extra[2]:
                        counts['over_if_A_charged_everywhere']+=1
                        if kind=='active':
                            assert c.get('22')==708 and '21' not in c and u>60
                            distances.append(separation(d,x,u))
                    k,l,ok=grade(u,c,kind=='thermal')
                    stats[k].append((u,l,ok,start,x,tuple(sorted(c.items()))))
                    counts['open']+=int(not ok)
                    counts['full']+=1
        assert h.hexdigest()==(ACTIVE if kind=='active' else THERMAL)
        assert counts['bytes']==counts['full']+counts['pairs']
        assert not counts['open']
        if kind=='active':
            limits=tuple(map(min,zip(*distances)))
            assert len(distances)==310 and limits==(838,1356,273)
            print('previous return, following flag, relative margin',limits)
            assert counts['bytes']==97280 and counts['full']==97001 and not counts['tail']
            expected={(322,True):(62822,378),(536,True):(30134,229),
                      (708,False):(1949,220),(708,True):(2096,36)}
        else:
            assert counts['bytes']==85852 and counts['full']==85504 and counts['tail']==241
            assert counts['short_or_plain_with_A_over']==543
            assert counts['over_if_A_charged_everywhere']==1038
            expected={(322,False):(57823,474),(536,False):(25411,398),(708,False):(2270,303)}
        assert {k:(len(v),max(r[0] for r in v)) for k,v in stats.items()}==expected
        print(kind,len(seen),counts)
        for k,v in sorted(stats.items()):
            worst=max(v,key=lambda row:row[0]-row[1])
            print(k,len(v),worst,'open',sum(not r[2] for r in v))
    print('releaseProof=False')

if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=7:raise SystemExit(__doc__)
    run(*[Path(x).resolve() for x in sys.argv[1:]])
