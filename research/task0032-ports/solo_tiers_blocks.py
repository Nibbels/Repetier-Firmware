"""X44 host stress at F5880 near the steady-run decision. CHECKOUT_1b16d032 ZIP_2995."""
from itertools import product
from pathlib import Path
import struct
import sys
from unittest.mock import patch
import solo_tiers_host as trial

solo=trial.solo
WIDTHS=(16,24,31,32,33,38,39,40,41,42,48,56,64,80,96,128,255)
CASES=tuple(product(WIDTHS,(0,150000,275000),(0,1,16,31,32,33,48,63)))


def path(width,pause,offset):
    fields=[1,256,0,20,10,10,0,0,0,0]
    distance=10
    for i in range(256):
        if i:
            wait=4000 if i<=16 else 2500
            if i>16 and (i+offset)%64==0:
                wait+=pause
            fields.append(wait)
            distance+=.05 if ((i-1)//width)%2 else .20
        fields.extend((10+distance,10,distance*17.5/256,5880))
    return ' '.join(map(str,fields))+'\n'


def xsteps(job):
    def f(x):
        return struct.unpack('<f',struct.pack('<f',x))[0]
    return int(f(f(float(job.split()[-4]))*f(152.38))+.5)-1524


def probe(root,policy):
    import trace_replay as trace
    import mixed_refill as replay
    play=trace.replay
    evidence={}
    def watch(text,name):
        text=trial.edit(text,name)
        anchor='        if (queued<reserveDepth) return withReserve(limit);'
        gate='false'
        if name=='stable':
            gate='stable>=MoveQueue::capacity && limit>=128'
        if name=='cadence':
            gate='stable>=MoveQueue::capacity && limit>=128 && limit<=n*200U'
        if name=='tiers':
            gate='queued<MoveQueue::capacity-2'
        return solo.study.replace(text,anchor,anchor+f"""
        if (queued>=MoveQueue::capacity-8 && ({gate}))
            std::printf("hit %u %u %u\\n",unsigned(queued),unsigned(n),unsigned(rate));""")
    def record(*args,**kwargs):
        out=play(*args,**kwargs)
        hits=[]
        for line in out.splitlines():
            if line.startswith('hit '):
                hits.append(tuple(map(int,line.split()[1:])))
            if line.startswith('timed '):
                evidence[CASES[len(evidence)]]=hits
                hits=[]
        assert not hits and len(evidence)==len(CASES)
        return out
    mixed=tuple((k,(xsteps(path(*k)),)) for k in CASES)
    with patch.object(solo.study,'variant',watch),patch.object(replay,'timed_path',path), \
         patch.object(solo,'CASES',()),patch.object(solo,'MIXED',mixed),patch.object(trace,'replay',record):
        rows=solo.scenarios(root,policy,True)
    result=dict(zip(CASES,rows,strict=True))
    for w in WIDTHS:
        assert len({result[w,0,i] for i in (0,1,16,31,32,33,48,63)})==1
    return result,evidence


def run(root,archive):
    solo.verify(root,archive)
    sys.path.insert(0,str(root/'research/task0044-lookahead'))
    import mixed_refill as replay
    assert path(32,150000,31)==replay.timed_path('blocks',4000,2500,31).replace(' 6000',' 5880')
    base=probe(root,'reference')[0]
    for name in ('tiers','stable','cadence'):
        rows,evidence=probe(root,name)
        assert all(base[k][:3]==rows[k][:3] for k in CASES)
        print('POLICY',name,len(CASES),flush=True)
        for width in WIDTHS:
            cases=[k for k in CASES if k[0]==width and (k[1] or not k[2])]
            counts=[sum(base[k][i]<rows[k][i] for k in cases) for i in range(3,8)]
            print(width,counts,sum(bool(evidence[k]) for k in cases),
                  sum(bool(h) and h[0][1]<10 for k,h in evidence.items() if k in cases))
        keys=[k for k in CASES if k[1] or not k[2]]
        expected={
            'tiers':((21,22),(1,9),(8,13),(31,193),(187,100)),
            'stable':((24,6),(0,15),(1,4),(19,64),(96,58)),
            'cadence':((0,0),(0,0),(0,0),(0,6),(19,6))}
        assert len(keys)==289 and trial.score(keys,base,rows)==expected[name]
        assert all(evidence[k] or base[k]==rows[k] for k in keys)
        assert sum(base[k]!=rows[k] for k in keys)=={'tiers':287,'stable':154,'cadence':25}[name]
        if name=='tiers':
            k=(32,150000,32)
            assert base[k][3:6]==(25,1,4) and rows[k][3:6]==(31,1,6)
        elif name=='stable':
            k=(56,150000,0)
            assert base[k][3:6]==(31,3,4) and rows[k][3:6]==(34,3,8)
        trial.summarize('all',keys,base,rows)
        for j in range(3,8):
            bad=[k for k in keys if base[k][j]<rows[k][j]]
            if bad:
                k=bad[0]
                print('FIRST',j,k,base[k],rows[k],evidence[k][:2])
    print('releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
