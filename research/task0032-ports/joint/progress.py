"""X44 #2995, linked PWM, grant, foreground and first/repeated TX verification."""
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path
import json
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from joint import (first_lease, grant_clock, grant_sensor, later_lease, later_quiet, pwmprice,
                   ready_age, resume, txforward, txolder, zmove_park, zmove_select, zmove_wait)

e,cache,run = resume.e,resume.cache,resume.run
replay = resume.replay


def sources():
    names = ('first_lease','grant_clock','grant_sensor','later_lease','later_quiet','progress',
             'pwmprice','ready_age','replay','resume','transfer','txforward','txolder',
             'zmove','zmove_park','zmove_select','zmove_wait')
    return {name+'.py':run.digest(HERE/(name+'.py')) for name in names}


def clocks(root,archive):
    result = []
    def inspect(g,start,ins,irq,*_):
        result.append(dict(quiet=later_quiet.linked(g,start,ins,irq,archive),
                           latch=later_lease.latch(ins,irq),grant=grant_clock.linked(ins,irq),
                           ready=ready_age.linked(g,start,ins,irq),
                           sensor=grant_sensor.linked(ins,irq),wait=zmove_wait.linked(ins,irq),
                           first=txforward.linked(g,start,ins,irq)))
    e.later.txready.phase.run(root,archive,follow=inspect)
    linked, = result
    linked['shared'] = grant_sensor.shared(root)
    return linked


def checks(root,observer,archive,jobs):
    tasks = dict(timers=partial(clocks,root,archive),
                 grant=partial(grant_clock.crosscheck,root,archive),
                 pwm=partial(pwmprice.check,root,observer,archive),
                 settings=partial(zmove_select.check,archive,root),
                 park=partial(zmove_park.check,archive,root))
    if jobs==1:
        return {key:fn() for key,fn in tasks.items()}
    with ProcessPoolExecutor(min(jobs,len(tasks))) as pool:
        futures = {key:pool.submit(fn) for key,fn in tasks.items()}
        return {key:f.result() for key,f in futures.items()}


def validate(linked):
    timers = linked['timers']
    assert timers['grant']==linked['grant']==[392,501,516]
    assert timers['latch']==dict(latchedCLI=109,latchedA=162)
    assert timers['quiet']['fromSelection']==2478 and timers['quiet']['minimumRX']==66
    assert timers['shared']==1024 and timers['sensor']['distance']==[429,446]
    assert timers['wait']['paths']==[61,74,78,84] and timers['wait']['waitThroughReturn']==116
    assert timers['ready']['standard']==ready_age.envelope()
    assert timers['ready']['longRX']==ready_age.envelope(968,1206,6)
    assert tuple(map(tuple,linked['pwm']))==pwmprice.B
    assert linked['settings']['earlyA']==162 and linked['settings']['masked']==2
    assert linked['park']['remainingCaller']=='0xa9c8' and linked['park']['directStores']==94


def classify(case,split,caps,peer,previous,clocks):
    initial = case[3]
    assert run.base.uart.counts(initial)==previous['open']
    # Preserve the full price of subsequent services in the extended tail.
    # Run the two independent order checks also on the shorter windows.
    amended = grant_clock.restrict(case)
    proof = pwmprice.Proof(zmove_select.Proof(caps))
    final,bounds = run.front.summarize(amended,split,verify=True,
                                       evaluate=partial(e.rx_tail.rectangles,proof))
    run.fewer(final,initial)
    closed = sorted(initial.keys()-final.keys())
    changed = [[hex(a),hex(b),initial[a,b].bit_count(),final.get((a,b),0).bit_count()]
               for a,b in sorted(initial) if initial[a,b]!=final.get((a,b),0)]
    result = dict(priorOpen=previous['open'],open=run.base.uart.counts(final),
                  closed=[[hex(a),hex(b)] for a,b in closed],changed=changed,
                  timerSites=len({a for a,b in final}),foregroundSites=len({b for a,b in final}),
                  timerBounds=bounds,timingGroups=run.base.dominance.summarize(bounds,case[2]))
    # These conditions need independent counters. A shared divider or
    # a non-retiring TX marker is not assumed for the main curves.
    if case[1]==84:
        result['nonRetiringTX'] = zmove_wait.qualify(case,split,caps,final)
    sensor = grant_sensor.KEY
    if sensor in final:
        selected = run.base.audit.replace(amended,{sensor:final[sensor]})
        limited = grant_sensor.Proof(proof)
        masks,_ = run.front.summarize(selected,split,verify=True,
                                       evaluate=partial(e.rx_tail.rectangles,limited))
        assert not masks and final[sensor].bit_count()==20
    without = {k:v for k,v in final.items() if k!=sensor}
    result['sharedDividerOpen'] = run.base.uart.counts(without)
    if peer:
        rows = bounds['byPair']
        # Reuse the new open set. Retain the longer foreground and PWM
        # charges when making any additional conditional arguments.
        limited = run.base.audit.replace(case,final)
        profiles = {}
        for profile in peer['regular']['profiles']:
            kept = e.later.residual(rows,peer['sites'],profile)
            profiles[profile] = [len(kept),sum(r[2] for r in kept)]
        assert profiles['prior1']==result['open']
        result['laterOpenUpper'] = profiles
        ordered = e.later_order.qualify(limited,split,caps,peer,rows)
        remain = ordered['settled']
        if case[0]=='recent':
            assert all(x[:2]==e.later_pwm.KEY for x in remain)
            # Phase test on the parent masks includes all narrower masks.
            assert previous['laterOrder']['settledAfterPhase']==[]
            remain = []
        ordered['settledAfterPhase'] = remain
        result['laterOrder'] = ordered
        result['laterQuiet'] = later_lease.qualify(limited,split,peer,rows,remain)
        first = txforward.qualify(limited,split,caps,clocks,rows)
        result['firstTX'] = first
        result['firstQuiet'] = first_lease.qualify(limited,split,first,rows)
        result['firstReady'] = ready_age.qualify(limited,split,rows)
        result['earlierA'] = txolder.qualify(limited,split,clocks,rows)
    return final,result


def group(args):
    record,split,caps,peer,prior,clocks = args
    model = record[0][:3]
    assert prior['model']==list(model) and (peer is not None)==(model[2]==1)
    result = dict(model=list(model))
    masks = []
    for label,case in zip(e.pending.LABELS,record,strict=True):
        assert case[:3]==model
        final,result[label] = classify(case,split,caps,peer,prior[label],clocks)
        masks.append(final)
    run.fewer(masks[1],masks[0])
    return result


def combine(data,prior,linked,jobs):
    validate(linked)
    e.rx_tail.geometry()
    cases,split,caps = data
    peers = {tuple(r['model']):r for r in prior['linked']['repeated']['models']}
    models = {tuple(r['model']):r for r in prior['models']}
    assert set(models)==set(cases)==cache.CASES and set(peers)=={k for k in cases if k[2]==1}
    args = [(cases[k],split,caps,peers.get(k),models[k],linked['timers']['first']) for k in sorted(cases)]
    if jobs==1:
        return list(map(group,args))
    with ProcessPoolExecutor(jobs) as pool:
        return list(pool.map(group,args))


def compute(*inputs,jobs=4,refresh=False):
    if not __debug__ or not 1<=jobs<=12:
        raise ValueError('Run with assertions enabled and 1 to 12 workers')
    scripts = sources()
    data,prior = resume.prepare(*inputs,jobs=jobs,refresh=refresh)
    root,observer,archive = inputs[:3]
    linked = checks(root,observer,archive,jobs)
    models = combine(data,prior,linked,jobs)
    if scripts!=sources() or prior!=json.loads(replay.replay(*inputs,jobs=jobs)):
        raise ValueError('Scripts or inputs changed during verification')
    result = dict(models=models,linked=linked,scripts=scripts,continuation=replay.RESULT,
                  projection=resume.DIGEST,conditional=True,firstGapOnly=True,independentChecks=True,
                  runHistory=False,physicalAcceptance=False,releaseProof=False)
    return cache.encode(result)+b'\n'


if __name__=='__main__':
    e.main(compute)
