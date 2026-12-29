"""X44 #2995, actual terminal services in the five remaining Z wait cases."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from joint import wait_check as parent, wait_direct as direct

require,cache = parent.require,parent.cache
s = direct.s
p = parent.run.p


def sources():
    names = ('wait_check','wait_direct','wait_settings','wait_stop_gap','wait_finish')
    return {f+'.py':p.run.digest(HERE/(f+'.py')) for f in names}


def linked(root,archive):
    result = []
    def inspect(*args):
        result.append(dict(gap=s.gap.linked(*args,archive=archive),
                           settings=s.linked(*args,archive=archive),
                           direct=direct.linked(*args,archive=archive)))
    s.due.solo_tx_phase.run(root,archive,follow=inspect)
    proof, = result
    assert proof['settings']['timer']==proof['gap']['pressure']==227
    assert proof['gap']['motion']==149
    return proof


def audit(case,split):
    return dict(gap=s.gap.audit(case,split),settings=s.audit(case,split),
                direct=direct.audit(case),continuous=direct.continuous(case))


def coverage(prior,checks):
    # Union of alternative sufficient conditions, never of phase counts.
    assert prior['pulse']==parent.run.wait_window.pulse()
    reports = []
    for model in prior['models']:
        name,tx,_ = model['model']
        assert model['directAndFaultBounds']==[0,0]
        if name!='broad':
            assert not model['remaining']
            continue
        tested = checks[str(tx)]
        assert all(row['tx']==tx for row in tested.values())
        original = prior['broad'][str(tx)]
        common = tested['direct']['allFive']
        same = tested['continuous']
        pcs = {q for pc,q in model['remaining'] if pc==hex(s.Z)}
        assert pcs==set(common['bySite'])==set(original['residual']['byForeground'])
        assert set(tested['gap']['cases'])==set(map(hex,s.stop.STOPS))
        assert set(original['afterStopAndIN'])=={hex(s.SET),hex(direct.CLI)}
        assert common['third']==1786+tx and common['timer']==1415+tx
        assert same['excludesHeatWait'] and same['shift']==tx-11
        assert tested['settings']['regular'][0]['third']==1364+tx
        assert len(pcs)==5 and model['waitingAndFaultBounds']==[5,50980]
        reports.append(dict(model=model['model'],prior=original['residual']['remaining'],
                            allReasons=[common['timer'],common['third']],
                            noHeatWaitQualified=[same['timer'],same['third']],
                            addresses=sorted(pcs),conditional=True))
    assert len(reports)==2
    # Positive queue and checked M116 marker and bed conditions only.
    # Other reasons keep the entire TX<=84 price.
    for tx,values in ((84,(719,)),(74,(730,754,756))):
        rows = prior['broad'][str(tx)]['terminal']
        for v in values:
            both = {pc:d for pc,n,d in rows if n==v}
            assert set(both)=={hex(direct.IN),hex(direct.CLI)}
            assert all(d['timer']<=1532 and d['third']<=1482 for d in both.values())
    for pc,row in checks['84']['direct']['allFive']['bySite'].items():
        if pc not in (hex(direct.CLI),hex(direct.IN)):
            assert row['timer']<=1532 and row['third']<=1482
    return dict(reports=reports,qualifiedQueue=[1532,1482])


def compute(*paths,jobs=4,refresh=False):
    require(__debug__ and 1<=jobs<=12,'Use active assertions and 1 to 12 workers')
    scripts = sources()
    _,prior = parent.accept(*paths,jobs=jobs,refresh=refresh)
    (cases,split,_),_ = p.resume.prepare(*paths,jobs=jobs)
    tasks = {'linked':(linked,paths[0],paths[2])}
    for tx in (74,84):
        tasks[str(tx)] = audit,cases['broad',tx,1][0],split
    if jobs==1:
        results = {k:fn(*args) for k,(fn,*args) in tasks.items()}
    else:
        with ProcessPoolExecutor(min(jobs,len(tasks))) as pool:
            futures = {k:pool.submit(fn,*args) for k,(fn,*args) in tasks.items()}
            results = {k:v.result() for k,v in futures.items()}
    images = results.pop('linked')
    conclusion = coverage(prior,results)
    require(scripts==sources() and prior==parent.accept(*paths,jobs=jobs)[1],
            'Changed terminal checks or parent')
    out = dict(conditional=True,firstGapOnly=True,releaseProof=False,runHistory=False,
               physicalAcceptance=False,scripts=scripts,parent=parent.RESULT,linked=images,
               cases=results,coverage=conclusion)
    raw = cache.encode(out)+b'\n'
    print('WAIT_TERMINAL',sha256(raw).hexdigest(),conclusion,'releaseProof=False')
    return raw


if __name__=='__main__':
    p.e.main(compute)
