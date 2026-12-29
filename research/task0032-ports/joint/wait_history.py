"""One regression command for the prepared grant and the X44 history exclusions."""
from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor
from contextlib import redirect_stdout
from functools import partial
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import (wait_ack, wait_bridge, wait_chain, wait_counts, wait_early, wait_end, wait_forward,
                   wait_inflight, wait_job, wait_job_e, wait_live, wait_origin, wait_packet,
                   wait_phase, wait_prior, wait_replay, wait_reverse, wait_series,
                   wait_supply, wait_zbound)

pair = wait_replay.pair
EXTRA = dict(job='8b8ff4f3c9b783cdfc239978a9d1f068be3f9797dbe4f392ae869164826e332c',
             costs='2f0bad845e63a7b549c0ee177ccadd28c1c368fea2e54364f2484fde017a202c')
PINS = dict(
    end='7112486b2493870963c544e7ad612ce6aa5a9b391c47f6d522cd27473f3c1192',
    live='0858e32d3c98708926ac6a6bb5130c851320b2f1f92ee7d284fcf831831d377e',
    zbound='90a26c77cfdbfb330b3fbbcd350d948b4943a0fc25bbae0351b2e03c1aaf25ca',
    bridge='bed9d17ce940f655ccaef7033a6c51a745ff08c132d2fae7573d72c4f4d7ef7c',
    supply='c5e17ab066cb0f8fbf2ca7a03fcc13d57740cb4279a20c62f2237f67a079bc27',
    jobE='f33b2c9543aff136928084c49ef14dae10ff47c87923e2210da2d4ca0b188ad3',
    replay='9bd3816e69afaf88a825225d9a8ebad4733ad2ebd7512f54f51ddc8e7c505600',
    reverse='37ad9d2b678f18de7ab30cf8335fda1a20c7ef3d05721794bac5ad219e15abdd',
    inflight='316f23b8aa29877aa2f0a0e509641f10b3c86eefa24ffa189acdd2b7e7481b58',
    packet='2ce22d7f171407ea76ec3cf3a995f6ef12e0cfb9a7395257a39f0cc57c73a69c',
    chain='532214e02441631e5597e52333b7c02773f0333fe7e1e139bd813406082f3168',
    prior='079584bb681c0e1e2b63644b32198d46be2991c6fe6642187ee757857c7b63f0',
    ack='079d08e8ab10b4acd02537f15a0455ed8f545b85bb5c2b00649881013a6870a0',
    forward='46feeeb64901804f870ece38c83580bed27f103115ac5cc89b64f13379a89a94',
    series='45c6e7668a0889b629699bda0d30acfd27dba6907616b4ebe708751e90c6a115')


def evaluate(root,inputs,*,sites):
    groups = dict(replay=wait_replay.evaluate,reverse=wait_reverse.evaluate,
                  inflight=wait_inflight.evaluate,packet=wait_packet.evaluate,
                  prior=wait_prior.evaluate,ack=wait_ack.evaluate,chain=wait_chain.evaluate,
                  zbound=wait_zbound.evaluate,bridge=wait_bridge.evaluate,
                  supply=wait_supply.evaluate,
                  series=partial(wait_series.evaluate,sites=sites))
    used = inputs[1].code.used
    results = {}
    for name,evaluator in groups.items():
        assert not used
        report = evaluator(root,inputs)
        assert used
        results[name] = report,sorted(used)
        used.clear()
    used.update(*(addresses for _,addresses in results.values()))
    return results


def validate(reports):
    hashes = {k:wait_replay.digest(report) for k,report in reports.items()}
    assert hashes==PINS,{k:h for k,h in hashes.items() if h!=PINS.get(k)}
    for report in reports.values():
        assert report['conditional'] and list(report['builds'])==list(pair.ORDER)
        assert not any(report[k] for k in ('runHistory','physicalAcceptance','releaseProof'))
    return hashes


def validate_extra(reports):
    hashes = {k:wait_replay.digest(report) for k,report in reports.items()}
    assert hashes==EXTRA and reports['costs']['build']==pair.ORDER[0]
    for report in reports.values():
        assert report['conditional']
        assert not any(report[k] for k in ('runHistory','physicalAcceptance','releaseProof'))
    return hashes


def after_exit(end,reverse):
    """Fixed I=36, old Timer1 at +40, emitted Z pulse, no new E booking."""
    assert end['timed'][36]['thirdBy']<0 and end['fixed36']['thirdBy']<0
    assert end['service']['costs']['idle']<=168
    # A held singleton stops at its first non-wait compare. Charge
    # even a full old compare and one wait before the disabling service.
    p = end['fixed36']
    assert -17966+p['retained']+p['extra']+p['turn']<0
    # If still enabled, P and W are both zero. Check the actual empty
    # vector, including a TX that clears a software marker.
    assert wait_reverse.COST['empty']==wait_early.COST['idle']==145
    latest = max(wait_supply.shifts.S)+2*wait_supply.F
    assert latest==794
    first_grid = min(40+3001,-1280+4096,256*64-213*64)
    assert first_grid==2752
    table = {}
    for tx in (74,84):
        bound = wait_early.line(tx,611,145,'early')
        assert bound['timer']<=first_grid-latest
        assert latest-40<=bound['tcnt1']<=bound['agePlusCounter']
        assert bound['firstRead']<1280 and bound['lastSelection']+82<1920
        for order in range(2):
            row = reverse[f'empty-{tx}-before-RX1-{order}']
            assert row==dict(first=bound['firstRead'],dropped=0,retained=0,strict=tx)
        table[tx] = bound['firstRead']
    return dict(firstRead=table,gridFromTx=first_grid-latest,firstGapOnly=True)


def ending(root,*paths):
    motion = static(wait_forward.check,root,*paths)
    return motion,wait_end.check(root,*paths,motion=motion)


def static(checker,*args):
    with redirect_stdout(sys.stderr):
        return checker(*args)


def check(root,observer,*paths,jobs=4):
    if not __debug__ or len(paths)!=4 or not 1<=jobs<=4:
        raise ValueError('Active assertions, four images and one to four workers required')
    root,observer,*paths = (Path(s).resolve() for s in (root,observer,*paths))
    pair.bind(paths)
    job = wait_job.check(root)
    if jobs==1:
        costs,sites = static(wait_counts.priced,root,observer,paths[0])
        motion,end = ending(root,*paths)
        live = wait_live.check(root,*paths,jobs=1)
        active = static(wait_job_e.check,root,*paths)
    else:
        with ProcessPoolExecutor(jobs) as pool:
            pwm = pool.submit(static,wait_counts.priced,root,observer,paths[0])
            movement = pool.submit(ending,root,*paths)
            occupied = pool.submit(wait_live.check,root,*paths,jobs=1)
            steps = pool.submit(static,wait_job_e.check,root,*paths)
            costs,sites = pwm.result()
            motion,end = movement.result()
            live,active = occupied.result(),steps.result()
    extra = validate_extra(dict(job=job,costs=costs))
    price = costs['pwm']
    rows = pair.collect(root,*paths,jobs=jobs,evaluate=partial(evaluate,sites=sites))
    assert len(rows)==len(pair.ORDER) and all(row==rows[0] for row in rows)
    first,pcs = rows[0]
    assert set(first)==set(PINS)-{'forward','jobE','live','end'}
    assert sorted(set().union(*(p for data,p in first.values())))==pcs
    parts = {k:[row[k] for row,_ in rows] for k in first}
    reports = dict(replay=wait_replay.summary(parts['replay']),forward=motion,jobE=active,live=live,end=end,
                   series=wait_series.summary(parts['series'],sites,price))
    common = dict(builds=list(pair.ORDER),conditional=True,prepared=True,runHistory=False,
                  physicalAcceptance=False,releaseProof=False)
    for name in ('ack','reverse','inflight','packet','prior','chain','zbound','bridge','supply'):
        report,addresses = first[name]
        data = dict(**common,distinctFetchedAddresses=len(addresses),perImage=report)
        if name in ('reverse','inflight','packet','prior'):
            data['firstGapOnly'] = True
        reports[name] = data
    extended = first['series'][0]['extended']
    counts = reports['series']['controllerCounts']
    assert len(extended)==9 and all(a>b for a,b in zip(extended,counts,strict=True))
    hashes = validate(reports)
    assert reports['replay']['modelLossReproduced']
    return dict(**common,checks=hashes,sourceAndReference=extra,
                job=dict(mesh=job['throughN270'],beforeN21=job['n21'],credit=active['credit']),
                afterExit=after_exit(end,reports['reverse']['perImage']['rows']),
                occupied=live['prices'],reverseAtExit=end['bounds'],lastReverse=end['timed'],
                supply=reports['supply']['perImage'],sharedImageAddresses=len(pcs),modelLossReproduced=True,
                historyExclusion=reports['series']['proof'],packetPositions=wait_origin.check(),
                previousCompare=wait_phase.phase_check(),extended=extended,
                cr16=reports['chain']['perImage']['proof'],
                backlog={
                    k:v['necessaryAtRenewal']['5'] for k,v in reports['ack']['perImage']['results'].items()})


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('source')
    parser.add_argument('observer')
    parser.add_argument('images',nargs=4,metavar='ZIP')
    parser.add_argument('--jobs',type=int,default=4)
    args = parser.parse_args()
    print(json.dumps(check(args.source,args.observer,*args.images,jobs=args.jobs),sort_keys=True))
