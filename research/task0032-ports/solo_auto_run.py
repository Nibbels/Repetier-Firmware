"""Offline X44 verification of the first RX gap. See solo_auto.md."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path

import solo_auto_audit as audit
import solo_auto_build as builds
import solo_auto_cache as cache
import solo_auto_cost as cost
import solo_auto_frontier as frontier
import solo_auto_dominance as dominance
import solo_auto_heat as heat
import solo_auto_uart as uart
import solo_auto_uart_pause as pause
import solo_auto_wait as wait
import solo_auto_sample as sample
import solo_auto_uart_drain as drain
import solo_auto_uart_clock as reset
import solo_auto_joint as joint
import solo_auto_joint_ret as ret
import solo_auto_guard as guard
import solo_auto_scanentry as entry
import solo_auto_transfer as date_transfer
import solo_auto_zlimit as zlimit


def z_clocks(case):
    model = dict(case[10])
    for pc,t in ((0xec24,619),(0xec26,618)):
        if pc in model:
            j, = model[pc]
            assert model[pc][j]==t+7
            model[pc] = {j:t}
    return (*case[:10],model,*case[11:])


def next_cases(record,published,bound,proof,clock,paired,return_pc,panel,scan_entry,verify):
    def refine(case,z15):
        resumed = pause.refine(published,case)
        after = bound.refine(audit.replace(case,resumed),z15=z15)
        assert all(bits and not bits & ~resumed[k] for k,bits in after.items())
        if verify:
            other = bound.refine(case,z15=z15)
            assert after==pause.refine(published,audit.replace(case,other))
        settled = drain.refine(proof,audit.replace(case,after))
        if verify:
            other = drain.refine(proof,case)
            again = pause.refine(published,audit.replace(case,other))
            assert settled==bound.refine(audit.replace(case,again),z15=z15)
        final = reset.refine(clock,audit.replace(case,settled))
        assert all(bits and not bits & ~case[3][k] for k,bits in final.items())
        if verify:
            other = reset.refine(clock,case)
            again = drain.refine(proof,audit.replace(case,other))
            resumed_last = pause.refine(published,audit.replace(case,again))
            assert final==bound.refine(audit.replace(case,resumed_last),z15=z15)
        steps = {k:uart.counts(x) for k,x in (
            ('reentry',case[3]),('pause',resumed),('wait',after),('drain',settled),('resetClock',final))}
        for name,fn in (('joint',lambda c:joint.refine(paired,c)),
                        ('return',lambda c:ret.refine(return_pc,c)),('panel',panel.refine),('scanEntry',scan_entry.refine),
                        ('faultClock',scan_entry.faultclock.refine)):
            left = fn(audit.replace(case,final))
            assert all(bits and not bits & ~final[k] for k,bits in left.items())
            if verify:
                other = fn(case)
                assert left=={k:b & other[k] for k,b in final.items() if b & other.get(k,0)}
            steps[name] = uart.counts(left)
            final = left
        sampled = sample.restrict(audit.replace(case,final))
        clipped = entry.revoke.restrict(scan_entry.revocations,sampled)
        return scan_entry.fault.restrict(clipped),steps
    normal,s1 = refine(record[0],False)
    special,s2 = refine(record[1],True)
    return (normal,special,record[2],dict(regular=s1,conditionalZ15=s2))


def process(args):
    record,split,verify = args
    regular,conditional,stage,counts = record
    z15 = z_clocks(conditional)
    def analyze(case):
        masks,report = frontier.summarize(case,split,verify=verify,evaluate=heat.rectangles)
        assert all(bits and not bits & ~case[3][k] for k,bits in masks.items())
        return audit.replace(case,masks),dict(open=uart.counts(masks),timerBounds=report,
                    timingGroups=dominance.summarize(report,case[2]),
                    foregroundSites=len({p for pc,p in masks}),
                    timerSites=len({pc for pc,p in masks}))
    regular,normal = analyze(regular)
    z15,special = analyze(z15)
    assert all(not bits & ~regular[3][k] for k,bits in z15[3].items())
    result = dict(model=list(regular[:3]),uartBeforeReentry=stage,intermediate=counts,
                  regular=normal,conditionalZ15=special)
    if regular[2]==1:
        # Keep the original conditional exit model as the sensitivity
        # reference. The stronger WAIT coupling is for the verified cap.
        sweep = cost.sweep(regular,exact=True,verify=verify)
        assert sweep['cleared'][0]==0 and sweep['openPhases'][0]==result['regular']['open'][1]
        result['exitSensitivity']=sweep
    return result


def check(rows):
    assert [tuple(x['model']) for x in rows]==sorted(cache.CASES)
    expected = {('broad',84):(328,322), ('broad',74):(310,310),
                ('recent',84):(259,253), ('recent',74):(247,247)}
    for row in rows:
        mode,tx,first = row['model']
        normal = row['regular']
        if first==1:
            assert (normal['open'][0],row['conditionalZ15']['open'][0])==expected[mode,tx]
            if mode=='recent':
                bound = 1314+tx
                assert (bound,bound) in normal['timerBounds']['allSufficient']
                assert (1230+tx,2330+tx) in normal['timerBounds']['allSufficient']
        for group in (normal,row['conditionalZ15']):
            bounds = group['timerBounds']
            assert all(x+y+z==group['open'][0] for a,x,y,z,t in bounds['rows'])
            assert len(bounds['byPair'])==group['open'][0]


def fingerprints():
    return {Path(p).name:sha256(Path(p).read_bytes()).hexdigest()
               for p in (__file__,frontier.__file__,audit.__file__,heat.__file__,date_transfer.__file__,
                         date_transfer.stamp.__file__,zlimit.__file__,pause.__file__,wait.__file__,
                         sample.__file__,sample.ticket.__file__,sample.thermal.__file__,drain.__file__,reset.__file__,joint.__file__,
                         dominance.__file__,ret.__file__,guard.__file__,entry.__file__,entry.revoke.__file__,entry.fault.__file__,entry.faultclock.__file__)}


def run(root,observer,archive,directory,*,jobs=4,verify=False,refresh=False,candidate=None,m205=None):
    if not __debug__:
        raise RuntimeError('enabled assertions required')
    if not 1<=jobs<=12:
        raise ValueError('jobs must be in [1,12]')
    scripts = fingerprints()
    transfer = None
    if candidate is not None:
        transfer = builds.compare(archive,candidate)
        if transfer['classification']=='firmware-date':
            review = date_transfer.review(archive,candidate)
            if not review['staticRx']:
                raise ValueError('date transfer refused: '+review['reason'])
            assert review['candidateArchive']==transfer['candidate']['archiveSha256']
            assert review['referenceArchive']==transfer['reference']['archiveSha256']
            transfer['staticOnly'] = review
        elif not transfer['reusable']:
            raise ValueError('cannot reuse RX input: '+transfer['classification'])
    calibration = zlimit.run(archive,m205) if verify or m205 else None
    assert builds.fingerprint(heat.PROOF)=='c0141993982d3a55f268e7da47bf4fd89f23c329e9ae2d07645eaf37e177ff6e'
    with heat.observe() as seen, sample.observe() as captures:
        cases,split,binding,hit = cache.prepare(root,observer,archive,directory,refresh=refresh)
    assert seen == (set() if hit else {(tag,*k) for tag in heat.PROOF for k in cache.CASES})
    assert bool(captures)==(not hit)
    sample.ownership(archive)
    records,hit2 = audit.prepare(cases,binding,root,archive,directory,refresh=refresh)
    print('RX_CACHE', 'base',hit, 'linked',hit2,flush=True)
    published = pause.prepare(archive)
    bound = wait.prepare(root,archive)
    proof = drain.prepare(archive,root)
    clock = reset.prepare(archive)
    paired = joint.prepare(root,archive)
    return_pc = ret.prepare(archive)
    panel = guard.prepare(archive,root)
    scan_entry = entry.prepare(archive,root)
    records = {k:next_cases(v,published,bound,proof,clock,paired,return_pc,panel,scan_entry,verify) for k,v in records.items()}
    # Dispatch heavy (first=1) models before the small comparative runs.
    tasks = [(records[k],split,verify) for k in sorted(records,key=lambda k:(k[2],k))]
    if jobs==1:
        rows = list(map(process,tasks))
    else:
        with ProcessPoolExecutor(jobs) as pool:
            rows = list(pool.map(process,tasks))
    rows.sort(key=lambda x:x['model'])
    check(rows)
    assert cache.inputs(root,observer,archive)==binding
    if candidate is not None:
        assert builds.inspect(candidate).info==transfer['candidate']
    assert scripts==fingerprints()
    return dict(schema=3,base=binding,linked=audit.key(binding),scripts=scripts,
                transfer=transfer,calibration=calibration,models=rows,independentChecks=verify,
                runHistory=False,releaseProof=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('root','observer','archive','directory'):
        parser.add_argument(name,type=Path)
    parser.add_argument('--candidate',type=Path)
    parser.add_argument('--m205',type=Path,help='one raw M205 response, offline only')
    parser.add_argument('--jobs',type=int,default=4)
    parser.add_argument('--report',type=Path,required=True)
    parser.add_argument('--refresh',action='store_true',help='rebuild both local checkpoints')
    parser.add_argument('--verify',action='store_true',help='also run independent order and cost checks')
    args = parser.parse_args()
    report = args.report.resolve()
    if args.m205 and report==args.m205.resolve():
        parser.error('report path must differ from M205 input')
    if report.suffix!='.json':
        parser.error('expected a local .json output path')
    result = run(*(p.resolve() for p in (args.root,args.observer,args.archive,args.directory)),
                 jobs=args.jobs,verify=args.verify,refresh=args.refresh,
                 m205=args.m205,candidate=args.candidate.resolve() if args.candidate else None)
    for row in result['models']:
        print('RX_OPEN',*row['model'],row['regular']['open'],'ifZ15',row['conditionalZ15']['open'])
    raw = cache.encode(result)+b'\n'
    cache.atomic(report,raw)
    print('RX_REPORT',sha256(raw).hexdigest(),'releaseProof=False')


if __name__ == '__main__':
    main()
