"""X44 #2995, project the confirmed RX bounds through normal queue admission."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from joint import step_check as step, zqueue_entry as entry, zqueue_rx as rx, zqueue_sense as sense

p,d = step.motion.p,step.d
accept = step.motion.r.accept
LABELS = p.e.pending.LABELS


def sources():
    paths = [HERE/(n+'.py') for n in ('step_check','zqueue_entry','zqueue_rx','zqueue_run','zqueue_sense')]
    paths.extend(HERE.parent/(n+'.py') for n in ('solo_tx_phase','solo_tx_slots','solo_auto_uart'))
    return {path.name:p.run.digest(path) for path in paths}


def linked(root,archive):
    found = []
    def inspect(g,start,ins,irq,*_):
        basic = rx.unblocked(entry.slots.bounds(g,start,ins,irq,unrestricted=True))
        tight = entry.linked(g,start,ins,irq)
        found.append(dict(dispatch=basic,bounded=tight))
    entry.solo_tx_phase.run(root,archive,follow=inspect)
    rows, = found
    return {k:dict(openings={hex(pc):ts for pc,ts in v.items()},
                   clocks={str(tx):rx.analyze(v,tx) for tx in (74,84)}) for k,v in rows.items()}


def profiles(root):
    data = sense.check(root)
    assert data['conditional'] and not data['releaseProof'] and data['wait']==320
    # Compare every snapshot covered by the interval proof to the
    # linked dispatcher predicates, including all intermediate integers.
    for key in ('stock','boundary'):
        row = data[key]
        n = row['maxTarget']+1
        assert n*n==row['pairs'] and row['margin']==321-n
        assert all(entry.route(t,x,True,320) in entry.ROUTES for t in range(n) for x in range(n))
    assert entry.route(sense.target(251),0,True,320) is None
    return data


def inputs(paths,jobs,refresh=False):
    active = step.checked(step.accept(*paths,jobs=jobs,refresh=refresh),step.motion.sources())
    # step.accept has checked the complete parent chain, including these
    # local results. Require their exact hashes again before using the rows.
    def read(key,suffix):
        path = paths[4]/(key+suffix)
        d.require(path.stat().st_size<=1<<20,'Oversized parent report')
        return path.read_bytes()
    base = accept.checked(read(accept.RESULT,'.progress.json'),p.sources())
    warm = d.checked(read(d.RESULT,'.warm.json'),d.e.sources())
    return base,warm,active


def project(row,warm,active):
    # The two Z positions are disjoint from the STEP and THIRD refinements.
    pairs = {(int(a,16),int(b,16)):n for a,b,n,_ in row['timerBounds']['byPair']}
    assert len(pairs)==len(row['timerBounds']['byPair'])
    assert row['open']==[len(pairs),sum(pairs.values())]
    assert all(0<n<=rx.COMMON.bit_count() for n in pairs.values())
    wait = {k:n for k,n in pairs.items() if k[0] in rx.BASE}
    assert wait[entry.CLI,0xe438]==rx.COMMON.bit_count()
    locations = {hex(pc):[len(v),sum(v)] for pc in rx.BASE
                 for v in [[n for k,n in wait.items() if k[0]==pc]]}
    assert warm['prior']==row['open']
    for a,b,n,value in warm['changes']:
        k = int(a,16),int(b,16)
        assert k[0] in (rx.s.THIRD,rx.s.STEP) and pairs[k]==n and 0<=value<n
        pairs[k] = value
    assert warm['open']==active['prior']==[sum(n>0 for n in pairs.values()),sum(pairs.values())]
    sites = {rx.s.THIRD,rx.s.STEP}
    assert sites.isdisjoint(rx.BASE)
    points = [row['open'],warm['open'],active['ageAndCapacity'],active['plusClear']]
    assert all(i>=k and j>=l for (i,j),(k,l) in zip(points,points[1:]))
    left = {k:n for k,n in pairs.items() if k not in wait and n}
    def remove(point):
        count,phases = point[0]-len(wait),point[1]-sum(wait.values())
        assert 0<=count<=phases<=count*rx.COMMON.bit_count()
        return [count,phases]
    assert remove(warm['open'])==[len(left),sum(left.values())]
    assert remove(active['plusClear'])==[remove(active['ageAndCapacity'])[i]-3*n
                                         for i,n in enumerate((1,rx.COMMON.bit_count()))]
    return dict(bySite=locations,removed=[len(wait),sum(wait.values())],
                **dict(zip(('queue','warm','ageAndCapacity','plusClear'),map(remove,points),strict=True)))


def combine(base,warm,active):
    rows = []
    models = [m for m in base['models'] if m['model'][2]==1]
    assert len(models)==4 and all(k[2]==1 for k in (m['model'] for m in models))
    for m,w,a in zip(models,warm['models'],active['models'],strict=True):
        assert m['model']==w['model']==a['model']
        results = {k:project(m[k],w[k],a[k]) for k in LABELS}
        rows.append(dict(model=m['model'],**results))
    return rows


def compute(*paths,jobs=4,refresh=False):
    scripts = sources()
    parents = inputs(paths,jobs,refresh)
    if jobs==1:
        proof = linked(paths[0],paths[2])
        result = profiles(paths[0])
    else:
        with ProcessPoolExecutor(2) as pool:
            graph = pool.submit(linked,paths[0],paths[2])
            result = pool.submit(profiles,paths[0]).result()
            proof = graph.result()
    models = combine(*parents)
    d.require(parents==inputs(paths,jobs) and sources()==scripts,'Changed queue checks or inputs')
    for m in models:
        print('Z_QUEUE',m['model'],m['regular'])
    report = dict(conditional=True,firstGapOnly=True,independentChecks=True,releaseProof=False,
                  runHistory=False,physicalAcceptance=False,scripts=scripts,parent=step.RESULT,
                  progress=accept.RESULT,warm=d.RESULT,models=models,linked=proof,profile=result)
    raw = p.cache.encode(report)+b'\n'
    print('Z_QUEUE_RX',sha256(raw).hexdigest(),'releaseProof=False')
    return raw


if __name__=='__main__':
    p.e.main(compute)
