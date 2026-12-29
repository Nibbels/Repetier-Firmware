"""X44 #2995, checked first-ready input and a separate arbitrary-offer pass."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import step_any, step_coverage as c

RESULT = 'cd18fd226e9de1e1608f0a6823f91dafe206bca894cd76e274f0cfda1c160fde'
p,r,g = c.p,c.r,c.g
MODELS = [['recent',74,1],['recent',84,1]]


def checked(raw,scripts):
    if sha256(raw).hexdigest()!=RESULT:
        raise ValueError('Different first-ready report')
    data = json.loads(raw)
    if (data['scripts']!=scripts or data['parent']!=c.step_accept.RESULT or
            [x['model'] for x in data['models']]!=MODELS or
            any(data[k] is not True for k in ('conditional','firstGapOnly','firstReady','independentChecks')) or
            any(data[k] is not False for k in ('runHistory','physicalAcceptance','releaseProof'))):
        raise ValueError('Wrong first-ready parent, checks, scope or model')
    c.validate(data['linked'])
    return data


def first(*paths,jobs=4,refresh=False):
    if not __debug__ or not 1<=jobs<=12:
        raise ValueError('Run with assertions enabled and 1 to 12 workers')
    path = paths[4]/(RESULT+'.first.json')
    scripts = c.sources()
    hit = path.exists() and not refresh
    if hit:
        c.step_accept.accept(*paths,jobs=jobs)
        if path.stat().st_size>1<<20:
            raise ValueError('Oversized first-ready report')
        raw = path.read_bytes()
    else:
        raw = c.compute(*paths,jobs=jobs,refresh=refresh)
    checked(raw,scripts)
    if c.sources()!=scripts:
        raise ValueError('Changed first-ready checks')
    if not hit:
        p.cache.atomic(path,raw)
    print('STEP_FIRST',RESULT,'cached',hit,'releaseProof=False')
    return raw


def assess(args):
    record,split,caps,model = args
    name,tx,first = record[0][:3]
    assert model['model']==[name,tx,first] and first==1
    proof = p.pwmprice.Proof(p.zmove_select.Proof(caps))
    plain = p.pwmprice.Proof(p.pwmprice.timer.Proof(caps))
    result = dict(model=model['model'])
    for case,label in zip(record,p.e.pending.LABELS,strict=True):
        assert case[:3]==(name,tx,first)
        data = model[label]
        prior = g.requirements(case,split,caps,data)
        active = step_any.refine(proof,plain,case,split,prior)
        assert set(active)==c.SITES-{r.KEY}
        counts = {(int(a,16),int(b,16)):n for a,b,n,points in data['timerBounds']['byPair']}
        assert [len(counts),sum(counts.values())]==data['open']
        changed = []
        for key,bits in sorted(active.items()):
            assert not bits&~c.union(prior[key].values())
            n = bits.bit_count()
            if n!=counts[key]:
                changed.append([*map(hex,key),counts[key],n])
                counts[key] = n
        closed = sum(row[3]==0 for row in changed)
        assert closed==(12 if name=='broad' else 14)
        remaining = [sum(n>0 for n in counts.values()),sum(counts.values())]
        assert remaining[0]+closed==data['open'][0]
        assert remaining[1]+sum(a-b for _,_,a,b in changed)==data['open'][1]
        assert counts[r.KEY]==g.COMMON.bit_count()
        result[label] = dict(prior=data['open'],open=remaining,closed=closed,changes=changed,
                             sites=len({a for (a,b),n in counts.items() if n}),
                             foreground=len({b for (a,b),n in counts.items() if n}))
    return result


def sources():
    return {n+'.py':p.run.digest(c.HERE/(n+'.py')) for n in ('step_any','step_replay')}


def compute(*paths,jobs=4,refresh=False):
    scripts = sources()
    raw = first(*paths,jobs=jobs,refresh=refresh)
    # This pass takes only linked facts from the first-ready stage.
    # All masks are reconstructed from the arbitrary-offer parent.
    data = r.accept.checked(r.accept.accept(*paths,jobs=jobs),p.sources())
    (cases,split,caps),prior = p.resume.prepare(*paths,jobs=jobs)
    assert prior['checkpoint']==p.e.pending.DIGEST
    selected = [m for m in data['models'] if m['model'][2]==1]
    tasks = [(cases[tuple(m['model'])],split,caps,m) for m in selected]
    assert len(tasks)==4
    if jobs==1:
        rows = list(map(assess,tasks))
    else:
        with ProcessPoolExecutor(min(jobs,len(tasks))) as pool:
            rows = list(pool.map(assess,tasks))
    if scripts!=sources() or raw!=first(*paths,jobs=jobs):
        raise ValueError('Different inputs or checks after run')
    for m in rows:
        print('STEP_ANY',m['model'],*(m[k]['open'] for k in p.e.pending.LABELS))
    output = dict(scripts=scripts,linked=RESULT,parent=r.accept.RESULT,models=rows,
                  clock=step_any.clock(),conditional=True,firstGapOnly=True,firstReady=False,
                  independentChecks=True,physicalAcceptance=False,runHistory=False,releaseProof=False)
    encoded = p.cache.encode(output)+b'\n'
    print('STEP_REPLAY',sha256(encoded).hexdigest(),'releaseProof=False')
    return encoded


if __name__=='__main__':
    p.e.main(compute)
