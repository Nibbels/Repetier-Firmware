"""X44 #2995. Align each hotend CLI with the complete binary wire and the active slot."""
from bisect import bisect_right
from collections import Counter
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_actual as actual

watch = actual.watch
BASE,WIDTH,CAP = 0xc63,65,40
IN,CLI = 0xe436,0xe438


def distance(lo,hi,packets):
    """Signed separation of closed intervals, zero also rejects exact contact."""
    if type(lo) is not int or type(hi) is not int or hi<lo or not packets:
        raise ValueError('Need a closed time range and a wire history')
    return min((max(start-hi,lo-end),n) for n,start,end in packets)


def timeline(d,obs):
    start = d['packets'][0][1]
    end = d['acknowledgements'][-1][1]
    depth,removed,ptr,initial = 0,0,0,None
    records = []
    # Apply each single-byte store. A high byte by itself is not a valid pointer.
    log = [(t,0,row) for row in obs if start<=(t:=row[0])<=end]
    log += [(t,1,(old,new)) for t,old,new,_ in d['depths']]
    for t,kind,row in sorted(log,key=lambda x:x[0]):
        if kind:
            old,new = row
            assert depth==old and abs(new-old)==1 and 0<=new<=CAP
            removed += new<old
            depth = new
            continue
        _,pc,a,v,head,tail,q,lo,hi = row
        assert ptr==lo+256*hi and q==depth
        if a==watch.ACTIVE+1:
            ptr = (ptr&255)+256*v
        if a==watch.ACTIVE:
            ptr = (ptr&0xff00)+v
            if ptr:
                index,rem = divmod(ptr-BASE,WIDTH)
                assert depth and 0<=index<CAP and rem==0
                if initial is None:
                    assert removed==0
                    initial = index
                assert (initial+removed)%CAP==index
        if pc in (IN,CLI):
            assert a==-1 and head==tail
            if ptr:
                assert depth and ptr==BASE+WIDTH*((initial+removed)%CAP)
            records.append((t,pc,q,ptr))
    assert depth==ptr==0 and initial==16
    return records


def services(d,obs):
    writes = [t for t,_,a,*_ in obs if a==actual.UDR]
    sent,empty = [],[]
    for due,t,end in d['rows']['26']:
        assert due==t and end-t in (61,74)
        if end-t==61:
            empty.append(end)
        else:
            sent.append(t+42)
    assert sent==writes
    return empty


def inspect(d,obs):
    entries = timeline(d,obs)
    empty = services(d,obs)
    heads = [t for t,_,a,*_ in obs if a==actual.HEAD]
    grants = [(t,v) for t,v in d['grants'] if t>=d['packets'][0][1]]
    assert len(entries)==2*len(grants)
    rows = []
    for before,at,(store,_) in zip(entries[::2],entries[1::2],grants,strict=True):
        t,pc,q,ptr = at
        assert pc==CLI and before==(t-1,IN,q,ptr)
        assert store-t in (291,295)
        cut = bisect_right(heads,t)
        idle = empty[bisect_right(empty,t)-1]
        assert heads[cut-1]<idle<t-1 and heads[cut]>t+537
        gap,n = distance(t-1,t+537,d['packets'])
        assert gap>0
        assert all(not t-1<=r[1]<=t+537 for r in d['rows']['26'])
        rows.append((t,q,ptr,t-1-idle,gap,n))
    assert rows[0][:3]==(120870383,8,0)
    assert min(r[3] for r in rows)==20713
    assert min((r[4],r[5]) for r in rows)==(5447,66)
    counts = Counter('active' if ptr else 'queued' if q else 'empty' for t,q,ptr,*_ in rows)
    times = [t for t,q,*_ in rows if q==0]
    return dict(ms=d['ms'],visits=len(rows),active=counts['active'],queued=counts['queued'],
                empty=times,wireMargin=min(r[4] for r in rows),txMargin=min(r[3] for r in rows),
                beforeWireEnd=sum(r[0]<=d['packets'][-1][2] for r in rows))


def run(root):
    root = Path(root)
    verified = actual.run(root)
    rows = []
    for report in verified['runs']:
        ms = report['ms']
        d,obs = [actual.load(root/f'pause-{ms}.{ext}',pin)
                 for ext,pin in zip(('json','obs'),actual.PINS[ms],strict=True)]
        rows.append(inspect(d,obs))
    assert [(r['visits'],r['active'],r['queued'],r['beforeWireEnd']) for r in rows]==[
        (20,19,1,17),(20,19,1,18),(21,20,1,19),(23,20,1,21)]
    assert [r['empty'] for r in rows]==[[],[],[],[149691170,151289013]]
    return dict(binary=verified['binary'],runs=rows,simulated=True,board='RF2000-X44',build=2995,
                physicalAcceptance=False,unconditionalPairReduction=0,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(run(*sys.argv[1:]),sort_keys=True))
