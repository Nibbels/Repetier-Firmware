"""X44 #2995. Match every packet byte and UDR read to the credited X endpoint."""
from bisect import bisect_left
from itertools import groupby
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_actual as actual, wait_wireprefix as wire

FLOW = actual.flow
PIN = '0414e63c457c562b90683152d3a6e0d31409484a4ccd1b2bb1906437816655ae'


def strictly_before(times,t):
    """Count prior events only. A tie would need an ordering proof."""
    k = bisect_left(times,t)
    if k<len(times) and times[k]==t:
        raise ValueError('Ambiguous observation at the same clock')
    return k


def endpoints(d):
    # The pause checker independently reconciles all retirements, warmups
    # and repeats with these physical rises. Retain both halves of a repeat.
    x = [(t,direction) for t,axis,direction,rise,*_ in d['pulses']
         if t>d['commands'][7] and axis==0 and rise]
    assert [s for _,s in x]==[False]*1402+[True]*7772
    assert all(t<u for (t,_),(u,_) in zip(x,x[1:]))
    start,last = {},{}
    k = 0
    for i,edges in FLOW.geometry().items():
        start[i],last[i] = x[k][0],x[k+edges-1][0]
        k += edges
    assert k==len(x)
    return start,last


def queue(changes):
    times,levels,idles = [],[0],[]
    for t,before,after,pc in changes:
        assert not times or t>times[-1]
        assert before==levels[-1] and 0<=after<=40
        assert (after-before,pc) in ((1,0x1707a),(-1,0x28484))
        if before==0 and times:
            idles.append([times[-1],t,t-times[-1]])
        times.append(t)
        levels.append(after)
    assert times and levels[-1]==0
    return (lambda t:levels[strictly_before(times,t)]),idles


def host(d):
    """Direct pause vs. inherited delay because the previous packet is still sending."""
    acks = dict(d['acknowledgements'])
    assert [j for j,_,_ in d['packets']]==list(range(15,274))
    carried = []
    for j,start,end in d['packets']:
        assert end-start==FLOW.CLOCK[j]
        if j>=20:
            release = acks[j-5]+640
            direct = start-max(previous,release)
            assert direct==(16000*d['ms'] if j==238 else 0)
            if j==238:
                assert max(previous,release)==d['before']
            if j>238 and previous>release:
                carried.append([j,previous-release])
        previous = end
    return carried


def compare(d,pub):
    """Byte ordinals start at one. HEAD and LF have different event times."""
    starts,ends = endpoints(d)
    levels,idle = queue(d['depths'])
    acks = dict(d['acknowledgements'])
    assert list(pub)==list(acks)==list(range(15,274))
    heads,lf = list(pub.values()),list(acks.values())
    assert all(t<u for events in (heads,lf) for t,u in zip(events,events[1:]))
    first,last = list(starts.values()),list(ends.values())
    def observe(t,n):
        # The X span is deliberately narrower than slot lifetime. Never
        # infer activity merely from a nonempty queue or a completed X.
        begun = strictly_before(first,t)
        done = strictly_before(last,t)
        assert done<=begun<=done+1
        return (levels(t),14+strictly_before(heads,t)-n,
                14+strictly_before(lf,t)-n,14+begun if begun>done else None)
    base = 68
    records = []
    for j,begin,end in d['packets']:
        n,i = j-4,j-5
        for k,value in enumerate(FLOW.PACKETS[j],1):
            t,u,b = d['reads'][base]
            assert t==begin+k*640 and b==value and t<u
            assert d['received'][base]==[t,b]
            base += 1
            if j>=21:
                wire_state,read_state = observe(t,n),observe(u,n)
                records.append((j,k,t,u,ends[i]-t,ends[i]-u,wire_state,read_state))
        assert t==end
    assert base==len(d['reads'])==len(d['received'])==5734
    assert len(records)==5534 and records[0][:2]==(21,1)
    return records,idle


def blocks(rows,key):
    """Consecutive ordinals, no merging over packet boundaries."""
    result = []
    for (j,state),group in groupby(rows,lambda r:(r[0],key(r))):
        chunk = list(group)
        if state:
            result.append([j,chunk[0][1],chunk[-1][1]])
    return result


def summarize(d,pub):
    carried = host(d)
    rows,idle = compare(d,pub)
    # Derive the same classifications independently at the two instants.
    def classes(read):
        state = 6+read
        return dict(late=blocks(rows,lambda r:r[4+read]<0),
                    empty=blocks(rows,lambda r:r[state][0]==0),
                    afterHead=sum(r[state][1]>=0 for r in rows),
                    afterLF=sum(r[state][2]>=0 for r in rows),
                    latestHead=blocks(rows,lambda r:r[state][1]==0),
                    latestLF=blocks(rows,lambda r:r[state][2]==0))
    c = classes(0)
    assert c==classes(1)
    changes = [[j,k,a[0],b[0]] for j,k,t,u,w,r,a,b in rows if a[0]!=b[0]]
    closest = [min((r[p],r[0],r[1]) for r in rows if r[p]>0) for p in (4,5)]
    before = min((pub[j-4]-u,j,k) for j,k,t,u,w,r,a,b in rows if b[1]<0)
    # All late packets lie wholly after the endpoint, not just a suffix.
    late = []
    for j,left,right in c['late']:
        subset = [r for r in rows if r[0]==j]
        assert left==1 and right==len(subset)==22
        span, = {s[3] for r in subset for s in r[6:]}
        late.append(dict(packet=j,move=j-5,firstLag=-subset[0][4],lastLag=-subset[-1][4],
                         readLag=-subset[-1][5],withinX=span))
    q242 = [r[6][0] for r in rows if r[0]==242]
    assert q242==[r[7][0] for r in rows if r[0]==242]
    samples = [r for r in rows if 238<=r[0]<=242]
    queueRange = [min(s[0] for r in samples for s in r[6:]),max(s[0] for r in samples for s in r[6:])]
    # Byte 1 of N242 is the last one received and read during the
    # empty interval. Keep the time of its first subsequent publication.
    if idle:
        boundary, = [r for r in rows if r[:2]==(242,1)]
        assert idle[0][0]<boundary[2]<boundary[3]<idle[0][1]
        assert [idle[0][1]-s for s in boundary[2:4]]==[485,448]
        assert boundary[6]==boundary[7]==(0,0,0,None)
        assert [r[:3] for r in d['depths'] if idle[0][1]<=r[0]<=samples[-1][3]]==[
            [151678784,0,1],[151678844,1,2],[151678904,2,3],[151679046,3,4],
            [151679768,4,5],[151680349,5,4]]
    return dict(ms=d['ms'],packets=len(set(r[0] for r in rows)),bytes=len(rows),perByte=wire.digest(rows),
                carried=carried,closest=closest,beforeAck=before,changes=changes,q242=q242,idle=idle,
                latePackets=late,queue238to242=queueRange,**c)


def run(root):
    if not __debug__:
        raise ValueError('Active assertions required')
    root = Path(root)
    parent = actual.run(root)
    if wire.digest(parent)!=PIN:
        raise ValueError('Different wait_actual report')
    rows = []
    for verified,ms in zip(parent['runs'],actual.watch.DELAYS,strict=True):
        assert verified['ms']==ms
        path = root/f'pause-{ms}.json'
        d = actual.load(path,actual.PINS[ms][0])
        obs = actual.load(path.with_suffix('.obs'),actual.PINS[ms][1])
        pub,depth,extra = actual.replies(d,obs)
        assert d['ms']==ms and depth[15]==verified['first'] and extra==verified['extra']
        item = summarize(d,pub)
        assert item['packets']==253
        rows.append(item)
    assert [r['ms'] for r in rows]==[0,200,275,500]
    assert [r['late'] for r in rows]==[[],[],[[238,1,22],[239,1,22]],[[j,1,22] for j in range(238,243)]]
    assert [r['afterHead'] for r in rows]==[0,110,110,122]
    assert [r['afterLF'] for r in rows]==[0,110,110,114]
    assert all(not r['empty'] and not r['idle'] for r in rows[:3])
    assert rows[-1]['empty']==[[j,1,22] for j in range(238,242)]+[[242,1,1]]
    assert rows[-1]['idle']==[[148510403,151678784,3168381]]
    assert rows[-1]['q242']==[0,3,4,5]+[4]*18
    assert [len(r['carried']) for r in rows]==[0,5,5,6]
    assert [r['queue238to242'] for r in rows]==[[39,40],[14,15],[3,3],[0,5]]
    assert [r['closest'] for r in rows]==[
        [(2790874,84,22),(2790759,84,22)],[(1060174,238,22),(1060068,238,22)],
        [(35809,240,22),(35776,240,22)],[(667430,243,22),(667397,243,22)]]
    assert [r['latestHead'] for r in rows]==[[],[[242,1,22]],[[242,1,22]],[[242,1,22],[243,11,22]]]
    assert [r['latestLF'] for r in rows]==[[],[[242,1,22]],[[242,1,22]],[[242,1,22],[243,19,22]]]
    assert [p['withinX'] for r in rows for p in r['latePackets']]==[235,235]+[None]*5
    assert rows[-1]['beforeAck']==(55,243,10)
    return dict(actual=PIN,build=parent['build'],board=parent['board'],runs=rows,
                simulated=True,physicalAcceptance=False,unconditionalPairReduction=0,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(run(*sys.argv[1:]),sort_keys=True))
