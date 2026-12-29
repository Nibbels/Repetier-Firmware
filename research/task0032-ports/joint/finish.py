"""Combine the two independent pair checks on top of a verified joint report."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from joint import ages, heatwait_marker, recheck, timer_retire, window

STOP = ['0x2d216','0x27812']
LABELS = ('regular','conditionalZ15')


def sources():
    paths = [HERE/(n+'.py') for n in ('ages','finish','heatwait_duty','heatwait_marker','recheck','timer_retire','window')]
    paths.extend(HERE.parent/'advance'/(n+'.py') for n in ('interval','spacing'))
    return {str(p.relative_to(HERE.parent)):recheck.joint.digest(p) for p in paths}


def heat_bound(model,price):
    """The all-A, all-T proof covers every larger A floor of this same model."""
    assert model['model']==['broad',74,1]
    for label in LABELS:
        bounds = model[label]['faults']['bounds']
        row, = [r for r in bounds if r[:2]==STOP]
        assert row[2:]==[386,786,377,10196,[[1,1]]]
        assert price<=row[3] and 74+row[2]+price+33<1280


def dispatch_bound(model,duty):
    # Only the long, accepted M116 shutdown can use the marker result.
    # The normal 84-clock check at F1=776 includes the uncut branch.
    assert model['model']==['broad',84,1]
    assert duty['markerExcluded'] is True and duty['queuedM116TX']==74
    assert recheck.joint.base.heat.PROOF['off'][0][0x27812][0]==107
    for label in LABELS:
        faults = model[label]['faults']
        row, = [r for r in faults['bounds'] if r[:2]==STOP]
        assert row[2:]==[386,776,367,10196,[[1,1]]]
        assert STOP not in faults['unresolved']['any']['nonHeatWait']
        assert 84+386+719+33<1280


def subtract(prior,closed,first):
    rows = prior['timerBounds']['byPair']
    removed = [r for r in rows if r[:2] in closed]
    kept = [r for r in rows if r[:2] not in closed]
    assert len(removed)==len(closed)==len(set(map(tuple,closed)))
    assert all(r[2]==10196 for r in removed)
    def count(items):
        return [len(items),sum(r[2] for r in items)]
    assert count(rows)==prior['open']
    result = dict(priorOpen=count(rows),closed=closed,open=count(kept))
    if first==1:
        limited = [r for r in kept if r[3]]
        curve = ages.envelope(limited)
        assert curve==prior['timingGroups']['common']['sufficientExceptUnresolved']
        result.update(sufficientExceptUnresolved=curve,
                      unresolved=[r[:2] for r in kept if not r[3]])
    return result


def planar(profiles,closed):
    """Apply globally settled pairs once, also in the narrower classes."""
    result = {}
    for label,profile in profiles.items():
        rows = profile['byPair']
        retained = [r for r in rows if r[:2] not in closed]
        assert [len(rows),sum(r[2] for r in rows)]==profile['open']
        assert ages.envelope(retained)==profile['sufficient']
        result[label] = [len(retained),sum(r[2] for r in retained)]
    return result


def combine(data,retirement,duty):
    assert retirement['reference']==recheck.RESULT and retirement['jointOrderChecks']
    assert recheck.cache.encode(data['heatWait'])==recheck.cache.encode({k:duty[k] for k in data['heatWait']})
    losses = duty['participantLoss']
    price = max(duty['heatWaitByLoss'][a&~b] for a,b in losses)
    assert price==783 and not duty['unsettledByTX']['74']
    special, = retirement['models']
    assert special['model']==['broad',84,1]
    cases = {tuple(m['model']):m for m in data['models']}
    assert set(cases)==recheck.cache.CASES
    heat_bound(cases['broad',74,1],price)
    dispatch_bound(cases['broad',84,1],duty)
    output = []
    for (name,tx,first),model in sorted(cases.items()):
        row = dict(model=model['model'])
        for label in LABELS:
            prior = model[label]
            if model['model']==special['model']:
                check = special[label]
                assert check['oldMasksEqual'] and check['priorOpen']==prior['open']
                row[label] = subtract(prior,check['closed'],first)
                assert check['open']==row[label]['open']
            else:
                closed = [STOP] if name=='broad' and tx==74 else []
                row[label] = subtract(prior,closed,first)
            if name=='broad' and tx==84:
                # The M116 provenance is an extra premise. Keep the
                # result without it in the main counts.
                settled = row[label]['closed']+[STOP]
                row[label]['conditionalDispatch'] = subtract(prior,settled,first)
        if first==1:
            row['conditionalPlanar'] = planar(model['regular']['conditionalPlanar'],
                                              row['regular']['closed'])
        output.append(row)
    return output


def run(root,observer,arduino,native,directory,raw,jobs):
    if not __debug__ or not 1<=jobs<=12:
        raise ValueError('Run with assertions enabled and 1 to 12 workers')
    data = recheck.verify(raw,recheck.joint.sources())
    scripts = sources()
    with tempfile.TemporaryDirectory() as tmp:
        report = Path(tmp)/'joint.json'
        report.write_bytes(raw)
        tasks = [(timer_retire.check,(root,observer,arduino,directory,report)),
                 (heatwait_marker.check,(arduino,root)),
                 (ages.run,(root,arduino,native,report)),
                 (window.check,(root,arduino,data))]
        if jobs==1:
            results = [fn(*args) for fn,args in tasks]
        else:
            with ProcessPoolExecutor(min(jobs,len(tasks))) as pool:
                calls = [pool.submit(fn,*args) for fn,args in tasks]
                results = [call.result() for call in calls]
    retirement,duty,checks,limits = results
    models = combine(data,retirement,duty)
    assert scripts==sources() and data==recheck.verify(raw,recheck.joint.sources())
    return dict(schema=1,joint=recheck.RESULT,baseline=recheck.BASE,scripts=scripts,
                models=models,retirement=retirement,duty=duty,ageChecks=checks,
                timer3=limits,physicalAcceptance=False,releaseProof=False,runHistory=False)
