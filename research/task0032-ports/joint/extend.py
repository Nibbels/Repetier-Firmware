"""X44 #2995, exact residual-mask replay including repeated TX and the RX tail."""
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path
import argparse
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from joint import (fgwait_motors, fgwait_retry, later, pending, restore_idle,
                   rx_tail, zpath_four, zpath_retry)

run,cache = pending.run,pending.cache
verify,recheck = pending.verify,pending.recheck


def sources():
    names = ('extend','fgwait','fgwait_motors','fgwait_retry','fgwait_scan','later','pending',
             'restore_idle','rx_tail','verify','zpath','zpath_four','zpath_retry')
    return {name+'.py':run.digest(HERE/(name+'.py')) for name in names}


def clocks(root,archive):
    nominal = zpath_retry.nominal(root)
    def inspect(g,start,ins,irq,*_):
        zpath_retry.zpath.linked(g,start,ins,irq,archive=archive)
        zpath_retry.linked(g,start,ins,irq,archive=archive)
        zpath_four.linked(g,start,ins,irq)
        assert fgwait_retry.linked(g,start,ins,irq)==337
        rx_tail.linked(g,start,ins,irq)
    later.txready.phase.run(root,archive,follow=inspect)
    return dict(nominal=nominal,short=rx_tail.SHORT,positive=rx_tail.POSITIVE)


def checks(root,observer,archive,directory,jobs):
    args = (root,observer,archive,directory,
            directory/(recheck.RESULT+'.joint.json'),directory/(verify.RESULT+'.supplement.json'))
    tasks = dict(repeated=partial(later.check,*args),timers=partial(clocks,root,archive),
                 settings=partial(restore_idle.check,archive,root),
                 motors=partial(fgwait_motors.check,archive,root))
    if jobs==1:
        return {name:fn() for name,fn in tasks.items()}
    with ProcessPoolExecutor(min(jobs,len(tasks))) as pool:
        futures = {name:pool.submit(fn) for name,fn in tasks.items()}
        return {name:f.result() for name,f in futures.items()}


def qualify(case,split,caps,peer):
    # A rule is applied only to its own subset. Keep alternative proofs
    # separate so that their old/new entry credits cannot accumulate.
    clocks = zpath_four.Proof(caps)
    motors,settings = fgwait_retry.Proof(caps),restore_idle.Proof(caps)
    special = {}
    counts = run.base.uart.counts
    def before(data,key,tree,*,verify=False):
        selected = clocks
        if key[1] in restore_idle.SITES:
            selected = settings
        elif key in fgwait_retry.PAIRS:
            selected = motors
        result = selected.rectangles(data,key,tree,verify=verify)
        if selected is not clocks:
            assert not result
            special[key] = selected is motors
        return result
    initial = case[3]
    partial_masks,_ = run.front.summarize(case,split,evaluate=before,verify=True)
    run.fewer(partial_masks,initial)
    narrowed = run.base.audit.replace(case,partial_masks)
    final,bounds = run.front.summarize(narrowed,split,verify=True,
                                     evaluate=partial(rx_tail.rectangles,clocks))
    run.fewer(final,partial_masks)
    groups = run.base.dominance.summarize(bounds,case[2])
    def pairs(keys):
        return [[hex(p),hex(q)] for p,q in sorted(keys)]
    only = dict(motor=pairs(k for k in special if special[k]),
                settings=pairs(k for k in special if not special[k]),
                timer=pairs(initial.keys()-special.keys()-partial_masks.keys()),
                rxTail=pairs(partial_masks.keys()-final.keys()))
    assert sum(map(len,only.values()))==len(initial)-len(final)
    result = dict(priorOpen=counts(initial),beforeRxTail=counts(partial_masks),
                  open=counts(final),closed=only,foregroundSites=len({q for _,q in final}),
                  timerBounds=bounds,timingGroups=groups)
    if peer:
        rows = bounds['byPair']
        sites = peer['sites']
        profiles = {}
        for profile in peer['regular']['profiles']:
            kept = later.residual(rows,sites,profile)
            profiles[profile] = [len(kept),sum(r[2] for r in kept)]
        assert profiles['prior1']==result['open']
        result['laterOpenUpper'] = profiles
        profile = 'offeredWithANoB'
        unresolved,limited = [],{}
        for pc,p,_,points in rows:
            gap = sites[pc]['earliestA'][profile]
            if gap is None:
                continue
            t = min((t for a,t in points if a<=gap),default=None)
            if t is None:
                unresolved.append([pc,p])
            elif t>1:
                limited.setdefault(t,[]).append([pc,p])
        assert len(unresolved)+sum(map(len,limited.values()))==profiles[profile][0]
        result['laterConditional'] = dict(profile=profile,unresolved=unresolved,
                                           sufficientTExceptUnresolved=max(limited,default=1),
                                           byRequiredT=sorted(limited.items()))
        stop = verify.finish.STOP
        if case[0]=='broad' and case[1]==84:
            hit, = [r for r in rows if r[:2]==stop]
            result['conditionalDispatch'] = [len(rows)-1,result['open'][1]-hit[2]]
    return final,result


def group(args):
    record,split,caps,peer = args
    k = record[0][:3]
    assert (peer is not None)==(k[2]==1)
    if peer:
        assert tuple(peer['model'])==k
    output = dict(model=list(k))
    seen = []
    for label,case in zip(pending.LABELS,record,strict=True):
        assert case[:3]==k
        mask,output[label] = qualify(case,split,caps,peer)
        seen.append(mask)
    run.fewer(seen[1],seen[0])
    return output


def combine(data,linked,jobs):
    cases,split,caps = data
    rx_tail.geometry()
    assert tuple(linked['timers']['short'])==rx_tail.SHORT
    assert tuple(linked['timers']['positive'])==rx_tail.POSITIVE
    assert linked['settings']['disarmed'] is True and linked['motors']['scanWait']<=608
    motor = linked['motors']
    assert motor['retire']=={'0x28454':414,'0x31464':290}
    assert (motor['scanCLI'],motor['scanA'],motor['scanReject'])==(183,162,61)
    peers = {tuple(r['model']):r for r in linked['repeated']['models']}
    assert set(cases)==cache.CASES and set(peers)=={k for k in cases if k[2]==1}
    args = [(cases[k],split,caps,peers.get(k)) for k in sorted(cases)]
    if jobs==1:
        return list(map(group,args))
    with ProcessPoolExecutor(jobs) as pool:
        return list(pool.map(group,args))

def extend(root,observer,arduino,native,directory,reference,*,jobs=4,refresh=False):
    if not __debug__ or not 1<=jobs<=12:
        raise ValueError('Run with assertions enabled and 1 to 12 workers')
    inputs = root,observer,arduino,native,directory,reference
    scripts = sources()
    data = pending.prepare(*inputs,jobs=jobs,refresh=refresh)
    cache.prepare(root,observer,arduino,directory)
    linked = checks(root,observer,arduino,directory,jobs)
    models = combine(data,linked,jobs)
    if scripts!=sources() or data!=pending.prepare(*inputs,jobs=jobs):
        raise ValueError('Changed scripts or inputs')
    return dict(models=models,linked=linked,scripts=scripts,checkpoint=pending.DIGEST,
                supplement=verify.RESULT,independentChecks=True,conditional=True,
                firstGapOnly=True,runHistory=False,physicalAcceptance=False,releaseProof=False)


def compute(*paths,**kwargs):
    return cache.encode(extend(*paths,**kwargs))+b'\n'


def main(method=compute):
    parser = argparse.ArgumentParser(description=__doc__)
    names = ('source','observer','arduino','native','cache','reference')
    for key in names:
        parser.add_argument(key,type=Path)
    parser.add_argument('--report',type=Path,required=True)
    parser.add_argument('--jobs',type=int,default=4)
    parser.add_argument('--refresh',action='store_true')
    args = parser.parse_args()
    paths = [getattr(args,n).resolve() for n in names]
    dest = args.report.resolve()
    if dest in paths or dest.suffix!='.json' or dest.is_relative_to(paths[4]):
        parser.error('Choose a separate .json output outside the cache')
    raw = method(*paths,jobs=args.jobs,refresh=args.refresh)
    recheck.cache.atomic(dest,raw)


if __name__=='__main__':
    main()
