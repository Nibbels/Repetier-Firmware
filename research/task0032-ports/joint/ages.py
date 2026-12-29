"""X44 #2995, invert all remaining pair curves against autonomous COMPA.
Use with SOURCE 2995.zip 1431.zip JOINT.json. See ages.md for conditions.
"""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(HERE),str(HERE/'advance')]
import spacing
from joint import recheck


def envelope(pairs):
    """Sweep every change of the required A at fixed T. Reject missing pairs."""
    curves = {(p,q):points for p,q,bits,points in pairs if bits and points}
    if len(curves)!=len(pairs):
        raise ValueError('Missing timing condition or duplicate pair')
    if not curves:
        return [[1,1]]
    answer = []
    for t in sorted({y for curve in curves.values() for _,y in curve}):
        possible = [min((x for x,y in c if y<=t),default=None) for c in curves.values()]
        if None not in possible:
            a = max(possible)
            if not answer or a<answer[-1][0]:
                answer.append([a,t])
    return answer[::-1]


def verify(data,rows):
    assert [(k,s,r) for i,k,s,r in rows if i==36]==[
        ('wait',2470,2322),('step',2544,2321),('dir',2744,2577)]
    checks,limits = 0,{}
    for model in data['models']:
        name,tx,first = model['model']
        if first!=1:
            continue
        profiles = model['regular']['conditionalPlanar']
        for label,profile in profiles.items():
            pairs = profile['byPair']
            assert profile['open']==[len(pairs),sum(b for _,_,b,_ in pairs)]
            curve = envelope(pairs)
            assert profile['sufficient']==curve
            a, = [x for x,t in curve if t==1]
            limits[name,tx,label] = a
            for x,t in curve:
                if x==1:
                    # No additional A deadline, even when already pending.
                    assert all(any(v==1 and w<=t for v,w in c) for _,_,_,c in pairs)
                    continue
                need = [min(v for v,w in c if w<=t) for _,_,_,c in pairs]
                for i,k,s,r in rows:
                    if i!=36:
                        continue
                    for gap in (s,r):
                        age = gap-x
                        assert age>=0 and all(gap-age>=v for v in need)
                        assert any(gap-(age+1)<v for v in need)
                        checks+=1
        if tx==84:
            for label in sorted(profiles):
                a = limits[name,tx,label]
                ages = [(k,s-a,r-a) for i,k,s,r in rows if i==36] if a>1 else None
                print('PLANAR_AGE',name,label,'A',a,'T',1,ages)
    assert len(limits)==16
    for name in ('broad','recent'):
        assert [limits[name,84,k] for k in ('flat','withCapacity','quietGrant','both')]==(
            [1160,1156,371,368] if name=='broad' else [1143,1088,260,1])
    return checks


def run(root,arduino,native,report):
    if not __debug__:
        raise RuntimeError('Assertions required')
    data = recheck.verify(report.read_bytes(),recheck.joint.sources())
    spacing.interval.sources(root)
    sys.path[:0] = [str(root/x) for x in ('tools/task0034','tools/task0032',
                                          'research/task0044-lookahead')]
    pair = arduino,native
    results = []
    for path,code in zip(pair,spacing.codes_for(pair),strict=True):
        minimum,tail = spacing.prefixes(code)
        rows = list(spacing.gaps(minimum,tail))
        assert spacing.interval.clocks(code)==[s for _,k,s,r in rows if k=='wait']
        assert spacing.probes(path,minimum,tail)==84 and spacing.controls(code)==10
        results.append(rows)
    assert results[0]==results[1]
    checks = verify(data,results[0])
    spacing.interval.sources(root)
    assert tuple(map(recheck.joint.digest,pair))==spacing.inventory.DURABLE
    print('PLANAR_DONE',checks,'conditional=True','releaseProof=False')
    assert checks==204
    return checks


if __name__=='__main__':
    run(*(Path(s).resolve() for s in sys.argv[1:]))
