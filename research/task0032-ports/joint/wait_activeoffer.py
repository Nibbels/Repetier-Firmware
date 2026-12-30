"""X44 #2995. Match every eligible long X exit to its UART shift timeline."""
from bisect import bisect_right
from collections import Counter
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_activevisits as active, wait_actual as actual, wait_activephase as phase

FRAME = 640
SITES = (0xe8f6,0xe802)
FLOORS = (1102,1123,1186,1465,1532)


def choice(ready,status,vector):
    """Time to UDRE in signed cycles. The register snapshot precedes the refresh."""
    if type(ready) is not int or vector not in (0,21,22,23,25,26):
        raise ValueError('Invalid opening')
    if status&32 and ready>0:
        raise ValueError('Premature UDRE')
    if vector in (21,22,23,25):
        return 'priorityReady' if ready<=0 else 'priorityBusy'
    if (vector==26)!=(ready<=0):
        raise ValueError('Incorrect selection')
    return 'tx' if vector else 'busy'


def intersections(d,rows,wire,ends):
    """Match local phase candidates with any Timer1, and all actual V2 overlaps."""
    timers = d['rows']['17']
    start,stop = d['packets'][0][1],d['packets'][-1][-1]
    packet = phase.packets(d)
    nested = {t:pc for t,pc,*_ in d['nested']}
    prior = {c+delta:c for _,_,_,delta,c in wire['hits']}
    timer = []
    for n,k,origin,delta,c in wire['hits']:
        assert 1<=delta<=85
        assert not any(c<=r[0]<c+delta and r[1]==SITES[1]
                       and active.visits.selected(r) for r in rows)
        if any(t<c+delta and u>c for _,t,u in timers):
            timer.append((n,k))
    overlaps = []
    for _,t,u in d['rows']['26']:
        if not start<=t<stop:
            continue
        i = bisect_right(ends,t)
        if ends[i]>u:
            continue
        x,read,*_ = d['reads'][i]
        n,k,_origin,_begin = packet[x]
        pc = nested.get(t)
        assert not pc or pc not in active.visits.SITES
        overlaps.append((n,k,hex(pc) if pc else None,x-t,read-x,x-prior[x] if x in prior else None))
    selected = [r for r in overlaps if r[2]]
    assert selected==([(240,10,'0x2ed9a',2,106,3),(240,11,'0x2d290',2,107,3)]
                      if d['ms']==275 else [])
    return dict(timer=timer,overlaps=overlaps)


def events(d,rows,obs):
    timers = d['rows']['17']
    times = [t for _,t,_ in timers]
    x = active.pulses(d,times,timers)
    _,_,_,made,sent = actual.replies(d,obs,history=True)
    pubs = [r[0] for r,_ in made]
    stores = [t for t,_ in sent]
    assert len(stores)==len(pubs)==2413 and pubs==sorted(pubs)
    tx = {t:u for _,t,u in d['rows']['26']}
    ends = [r[0] for r in d['reads']]
    assert len(ends)==5734 and all(b-a>=FRAME for a,b in zip(ends,ends[1:]))
    last = {}
    out = []
    count = 0
    for row in rows:
        t,pc,fg,_,_,mask,status,h,b,depth,ptr,v = row
        if pc not in SITES or not active.visits.selected(row):
            continue
        i = active.owner(t,times,timers)
        if i not in x or x[i][-1]:
            continue
        n,k,rise,_ = x[i]
        assert rise<t and ptr and depth
        if pc==SITES[0]:
            assert i not in last
            last[i] = row
            continue
        count += 1
        jmp = last.pop(i)
        assert jmp[2]==fg
        if not mask&32:
            continue
        j = bisect_right(stores,t)
        p = bisect_right(pubs,t)
        assert 0<j<=p<=j+63 and (h,b)==(p%64,j%64)
        write,end = sent[j-1]
        assert write<t and not (j<len(sent) and sent[j][0]==t)
        wait = end-FRAME-t
        prior = write-42
        assert prior in tx and tx[prior]-prior in (74,78,84)
        assert j>=2 and times[i]<prior<t and sent[j-2][1]>write
        # The previous pending byte moved to the shifter at prior-age.
        age = prior-(end-2*FRAME)
        assert age>=0 and t-prior+age+wait==FRAME
        result = choice(wait,status,v)
        if not jmp[-1]:
            assert jmp[0]==t-2 and jmp[5]&32
            assert write<jmp[0] and wait>=-1
        ahead = bisect_right(ends,t)
        next_rx = ends[ahead]-t if ahead<len(ends) else None
        pending = ahead>0 and d['reads'][ahead-1][1]>=t
        if v==26:
            assert not pending and tx[t]-t==(74 if p>j else 61)
            assert not next_rx or next_rx>tx[t]-t
            if p>j:
                assert stores[j]==t+42
        out.append(dict(n=n,k=k,t=t,pc=hex(fg),gap=times[i+1]-t,due=timers[i+1][0]-t,
                        jmp=jmp[-1],sinceP=t-prior,ageAtP=age,ready=wait,fill=p-j,result=result,vector=v,
                        observed=bool(status&32),rx=next_rx,pending=pending))
    assert count==6430 and not last
    wire = phase.compare(d,sent)
    return out,dict(wire,**intersections(d,rows,wire,ends))


def load(root,ms):
    prefix = Path(root)/f'pause-{ms}'
    data,obs = [actual.load(prefix.with_suffix(ext),pin)
                for ext,pin in zip(('.json','.obs'),actual.PINS[ms],strict=True)]
    assert data['ms']==ms
    return events(data,active.visits.checked(root,ms)[1],obs)


def count(rows):
    return dict(n=len(rows),outcome=Counter(r['result'] for r in rows),
                soonest=min((r['ready'] for r in rows if r['ready']>0),default=None),
                rx84=sum(r['rx'] is not None and r['rx']<=84 for r in rows),
                pending=sum(r['pending'] for r in rows))


def classify(rows):
    picks = [r for r in rows if r['result']=='tx']
    tight = [r for r in rows if r['gap']<1123]
    assert [(r['n'],r['k']) for r in tight]==[(15,94),(15,1315),(27,11),(47,26)]
    assert [(r['n'],r['k']) for r in picks]==[(19,15),(158,25)]
    assert [(r['sinceP'],r['ageAtP'],r['ready']) for r in picks]==[(453,187,0),(640,1,-1)]
    assert [r['ready'] for r in tight]==[327,558,486,526]
    return dict(armed=count(rows),tight=tight,picks=picks,
                nextRxMin=min(r['rx'] for r in rows if r['rx'] is not None),
                jump=Counter(r['jmp'] for r in rows),
                snapshot=sum(r['observed'] for r in rows),
                below={k:count([r for r in rows if r['gap']<k]) for k in FLOORS})


def run(root):
    if not __debug__:
        raise ValueError('Assertions required')
    rows = {ms:load(root,ms) for ms in actual.PINS}
    assert [len(v) for v,_ in rows.values()]==[188,189,170,175]
    runs = {ms:dict(classify(data),phase=check) for ms,(data,check) in rows.items()}
    for ms,row in runs.items():
        assert row['tight']==runs[0]['tight'] and row['picks']==runs[0]['picks']
        assert row['below'][1123]['soonest']==327 and row['below'][1532]['soonest']==92
        arm = row['armed']
        assert row['jump']=={0:arm['n']} and row['snapshot']==0
        assert arm['outcome']==dict(tx=2,busy=arm['n']-2) and not arm['pending'] and not arm['rx84']
        w = row['phase']
        expected = [(20,k,15,35) for k in range(7,13)]
        if ms==275:
            expected.extend((240,k,238,3) for k in range(7,14))
        assert [x[:4] for x in w['hits']]==expected
        assert w['counts']['jumpOrATime']==w['counts']['jumpTime']==len(expected)
        assert w['timer']==([(240,k) for k in range(8,12)] if ms==275 else [])
    return dict(runs=runs,build=2995,simulated=True,physicalAcceptance=False,
                unconditionalPairReduction=0,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(run(sys.argv[1]),sort_keys=True))
