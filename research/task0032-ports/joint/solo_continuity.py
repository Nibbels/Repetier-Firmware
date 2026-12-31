"""X44 #2995. Compare signed pulse coordinates at homologous G1 exits."""
from bisect import bisect_right
from itertools import accumulate
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_actual as actual, wait_job as job

# N264 and N265 retire together. Do not invent a separate slot for N264.
LINES=tuple(n for n in range(230,271) if n!=264)
START=dict(x=1432,e=0,z=256)


def coordinates(edges,start):
    times=[t for t,s in edges]
    if any(s not in (-1,1) for t,s in edges) or any(t>=u for t,u in zip(times,times[1:])):
        raise ValueError('Different pulse order or sign')
    values=list(accumulate((s for t,s in edges),initial=start))
    return lambda t:values[bisect_right(times,t)]


def marks(ms,depths):
    """Fixed ordinal mapping independent of the pulse counts being tested."""
    if ms not in (275,500):
        raise ValueError('Expected reference pause')
    exits=[(t,b) for t,a,b,_ in depths if a>b]
    if len(exits)!=257+4*(ms==500) or any(t>=u for (t,_),(u,_) in zip(exits,exits[1:])):
        raise ValueError('Different retirement count')
    if ms==500 and [q for _,q in exits[224:229]]!=[0,4,5,6,7]:
        raise ValueError('Missing warm-up after N237')
    # 217 prior retirements, four extra warm-ups at 500 ms after N237.
    pairs=[exits[217+i+4*(ms==500 and n>237)] for i,n in enumerate(LINES)]
    if [q for _,q in pairs[7:9]]!=({275:[6,12],500:[0,13]}[ms]):
        raise ValueError('Different stop history')
    return dict(zip(LINES,pairs,strict=True))


def signal(data):
    start=data['commands'][7]
    finish=data['commands'][264]   # M114 after M400
    assert data['checkpoints'][7][1:6]==[start,1432,0,256,0]
    assert data['checkpoints'][264][1:6]==[finish,7802,0,254,896]
    edges=dict(x=[],e=[],z=[])
    for t,axis,positive,rise,*_ in data['pulses']:
        if start<t<finish and rise:
            if axis not in (0,2):
                raise ValueError('Unexpected Y motion')
            edges['z' if axis else 'x'].append((t,1 if positive else -1))
    edges['e']=[(t,s) for t,s,rise,_ in data['extruder'] if start<t<finish and rise]
    return edges,finish


def differences(a,b):
    if list(a)!=list(b) or not a:
        raise ValueError('Unmatched landmarks')
    delta={n:v-b[n] for n,v in a.items() if v!=b[n]}
    return dict(first=next(iter(delta),None),last=next(reversed(delta),None),
                peak=max(map(abs,delta.values()),default=0),different=len(delta),
                end=delta.get(next(reversed(a)),0))


def controls(edges,at,start,n):
    """Faults in the signed record only. Keep the actual sampling clock fixed."""
    def sample(seq):
        value=coordinates(seq,start)
        return {k:value(t) for k,t in at.items()}
    original=sample(edges)
    i=next(i for i,(t,s) in enumerate(edges) if at[n-1]<t<=at[n] and s==1)
    t,_=edges[i]
    lost=edges[:i]+edges[i+1:]
    double=edges[:i+1]+[(t+1,1)]+edges[i+1:]
    delayed=sorted(lost+[(at[n]+1,1)])
    tests=[differences(sample(e),original) for e in (lost,double,delayed)]
    assert [r['end'] for r in tests]==[-1,1,0]
    assert all(r['first']==n and r['peak']==1 for r in tests)
    assert tests[-1]['different']==1
    return len(tests)


def run_one(data,xs,mesh):
    ms=data['ms']
    points=marks(ms,data['depths'])
    edges,end=signal(data)
    at={n:t for n,(t,_) in points.items()}
    xdates=[t for t,s in edges['x']]
    # Sample X at the independent retirement, E and Z after any tail
    # immediately before the next X rise or the post-M400 command.
    before={n:xdates[bisect_right(xdates,t)]-1 if n<270 else end-1 for n,t in at.items()}
    values={k:coordinates(v,START[k]) for k,v in edges.items()}
    rows={}
    total=0
    for axis,value in values.items():
        clock=at if axis=='x' else before
        rows[axis]={n:value(t) for n,t in clock.items()}
        fault_at=(240 if ms==275 else 241) if axis=='z' else 238
        total+=controls(edges[axis],clock,START[axis],fault_at)
    assert rows['x']=={n:xs[n-14] for n in LINES}
    assert all(values['x'](before[n])==rows['x'][n] for n in LINES)
    assert [values[k](end) for k in ('x','z','e')]==[xs[-1],mesh[xs[-1]],896]
    targets={n:mesh[x] for n,x in rows['x'].items()}
    assert all(targets[n]-rows['z'][n] in (0,1) for n in LINES)
    moves=[(values['x'](t),s) for t,s in edges['z'] if values['x'](t)>=xs[216]]
    assert all(s==1 for _,s in moves)
    rises=[x for x,_ in moves]
    expected=[x for x in mesh if x>xs[216] and mesh[x]>mesh[x-1]]
    assert expected==[6857,7238,7619]
    lags=[x-y for x,y in zip(rises,expected,strict=True)]
    assert min(lags)>=0
    return rows,dict(controls=total,zAtX=rises,zLagX=lags,zBehind=[n for n in LINES if targets[n]!=rows['z'][n]])


def run(directory):
    if not __debug__:
        raise ValueError('Enable assertions')
    xs=job.moves()
    mesh=dict(enumerate((z+256 for z in job.heights(job.profile(),xs[216:])),start=xs[216]))
    traces,results={},{}
    for ms in (275,500):
        data=actual.load(directory/f'pause-{ms}.json',actual.PINS[ms][0])
        assert data['ms']==ms
        traces[ms],results[ms]=run_one(data,xs,mesh)
    diff={k:differences(traces[275][k],traces[500][k]) for k in START}
    assert all(not d['end'] for d in diff.values())
    points={n:[traces[275]['x'][n]]+[traces[ms][k][n] for k in ('e','z') for ms in (275,500)]
            for n in LINES}
    return dict(build=2995,releaseProof=False,physicalAcceptance=False,
                points=points,difference=diff,results=results)


if __name__=='__main__':
    print('SOLO_CONTINUITY',json.dumps(run(Path(sys.argv[1])),sort_keys=True))
