"""X44 #2995, sufficient COMPA delay from a single Timer0 state at TX."""
from hashlib import sha256
from pathlib import Path
import runpy
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import accept, clock_limits

TIMER = '1517ac5a80ead6ae2aa8b2d3914784be8394469b8e46e9d6af134f06e6453636'
GRID = 16384
LABELS = ('regular','conditionalZ15')


def state(counter,compare,*,clear,stable,retained,edge=1):
    """Lower bound on A. Without clean history keep the original floor."""
    if not (all(type(v) is int for v in (counter,compare,edge))
            and 0<=counter<256 and 0<=compare<256 and 1<=edge<=64):
        raise ValueError('Invalid Timer0 sample')
    if clear is not True or stable is not True or retained is not False:
        return 1
    return ((compare-counter)%256)*64+edge


def min_ticks(a):
    assert 1<=a<=GRID-63
    d = (a-1+63)//64
    assert (d-1)*64+1<a<=d*64+1
    return d


def clocks(root):
    """Check all phase/distance combinations in the unchanged peripheral model."""
    if not __debug__:
        raise ValueError('Run with assertions')
    path = Path(root)/'tools/task0032/avr_peripherals.py'
    assert sha256(path.read_bytes()).hexdigest()==TIMER
    timer = runpy.run_path(str(path))['NormalTimer']
    clean = dict(clear=True,stable=True,retained=False)
    count = 0
    for p in range(GRID):
        # Overflow at p+1. Shift TCNT0 through every byte, including wrap.
        q,edge = 255-p//64,1+p%64
        dev = timer(8,64,64-edge,q)
        assert not dev.flags and not dev.retained_matches and dev.due(1)==p+1
        for ocr in range(256):
            # Independent initial states at cycle zero, no write during a run.
            dev.ocr[0] = ocr
            actual = dev.due(2)
            assert actual==state(q,ocr,edge=edge,**clean)
            assert actual>=state(q,ocr,**clean)
            count += 1
    for phase in range(64):
        for d in (0,1,2,21,22,23,24,37,38,255):
            dev = timer(8,64,phase,245,((245+d)%256,0))
            when = dev.due(2)
            dev.advance(when-1)
            assert not dev.flags&2
            dev.advance(when)
            assert dev.flags&2 and dev.due(2)==when
    assert count==GRID*256 and sha256(path.read_bytes()).hexdigest()==TIMER
    return count


def alone(pairs):
    """Invert every pair at T=1. Retain the full old mask on failure."""
    assert pairs and all(0<n<=10196 for _,_,n,_ in pairs)
    assert len({(p,q) for p,q,n,c in pairs})==len(pairs)
    gates = {}
    for p,q,n,curve in pairs:
        assert all(1<=x<=GRID-63 and y>=1 for x,y in curve)
        gates[p,q] = min((x for x,y in curve if y==1),default=None)
    def remaining(a):
        left = [(p,q,n) for p,q,n,c in pairs if not any(t==1 and x<=a for x,t in c)]
        assert left==[(p,q,n) for p,q,n,_ in pairs
                      if gates[p,q] is None or gates[p,q]>a]
        return [len(left),sum(n for _,_,n in left)]
    levels = sorted({0,2,22,24,38}|{min_ticks(a) for a in gates.values() if a is not None})
    table = [[d,*remaining(64*d+1)] for d in levels]
    unresolved = [[p,q] for (p,q),a in gates.items() if a is None]
    maximum = max(a for a in gates.values() if a is not None)
    assert remaining(maximum)==remaining(GRID)==table[-1][1:]
    assert table[-1][1]==len(unresolved)
    assert maximum==1 or remaining(maximum-1)[0]>len(unresolved)
    return dict(byTicks=table,latestNeeded=maximum,needTimer1=unresolved)


def analyze(data):
    results = []
    for m in data['models']:
        name,tx,first = m['model']
        if first!=1:
            continue
        row = dict(model=m['model'])
        for label in LABELS:
            r = m[label]
            pairs = r['timerBounds']['byPair']
            assert r['open']==[len(pairs),sum(n for _,_,n,_ in pairs)]
            early = [v for v in pairs if v[0]=='0xec24']
            assert clock_limits.ages.envelope(early)==[[tx+2,1]]
            result = alone(pairs)
            assert result['byTicks'][0]==[0,*r['open']]
            row[label] = result
        results.append(row)
    assert sorted(m['model'] for m in results)==[[n,t,1] for n in ('broad','recent') for t in (74,84)]
    return results


if __name__=='__main__':
    if len(sys.argv)!=3 or not __debug__:
        raise SystemExit('wait_counter.py SOURCE PROGRESS.json with assertions')
    root,report = map(Path,sys.argv[1:])
    base = accept.checked(report.read_bytes(),accept.p.sources())
    print('TIMER0_STATES',clocks(root))
    for row in analyze(base):
        print('COMPA_ONLY',row['model'],row['regular'],'releaseProof=False')
