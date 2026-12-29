"""One regression command for the three X44 short entries and the positive control."""
from argparse import ArgumentParser
from functools import partial
from pathlib import Path
import json
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from joint import (wait_bridge, wait_cadence, wait_clamp, wait_close, wait_debt, wait_earlier,
                   wait_junction, wait_phaselevel, wait_prior, wait_pulse, wait_release,
                   wait_replay, wait_return, wait_settle, wait_span)

pair,digest = wait_replay.pair,wait_replay.digest
MODULES = dict(span=wait_span,release=wait_release,settle=wait_settle,cadence=wait_cadence,
               clamp=wait_clamp,earlier=wait_earlier,pulse=wait_pulse,debt=wait_debt,
               bridge=wait_bridge,prior=wait_prior)
PINS = dict(
    span='1a9e8fa55d0a982a181d6544438a811de63cae0f3218b918cf425077e7a84075',
    release='c8f8cc7e8420de8ce6822502b6502d18e991bed8ac207626100192a170c3a902',
    settle=wait_close.ARM,timer=wait_close.PIN,
    direct='679c02adcb2f8c02702dbcc84fabe70ece731194bc0c3cf36611bd675893e310',
    cadence='1cd0772d83f95d87e486e99eb0d35af2f726252a9a6319585123e56ea6152e36',
    clamp='ed86b15662dc108c5c8f3d0fc5a3423606344fdcdbfaf7b999120d19e4a1d4fe',
    earlier='085a329398a0014b9147be3f20db5ddecada2c695de078e154eaf63acd02c4bb',
    pulse='8f9d29bb4656f09f90516618aca9b3691f4a89604c28cc47f86851ce679f1d08',
    debt='1e49b32dd5c9988fd49c90fa8d30b45f2942c99a2a3a2ed3f0dd02e5beabba4f',
    bridge='bed9d17ce940f655ccaef7033a6c51a745ff08c132d2fae7573d72c4f4d7ef7c',
    prior='079584bb681c0e1e2b63644b32198d46be2991c6fe6642187ee757857c7b63f0',
    junction='5c2a75536bd2a71532f41909f1a612da8436d339262a87918e2cbe013af1208e',
    levels='10aed1b90371f46b7f0d5426b51e189609483186efbe4d320e4e28feefbb6d27')
STATUS = dict(conditional=True,runHistory=False,physicalAcceptance=False,releaseProof=False)


def modules(levels):
    return {**MODULES,'levels':wait_phaselevel} if levels else MODULES


def evaluate(root,inputs,*,levels):
    used = inputs[1].code.used
    results = {}
    for key,module in modules(levels).items():
        assert not used
        report = module.evaluate(root,inputs)
        assert used
        results[key] = report,sorted(used)
        used.clear()
    used.update(*(pcs for _,pcs in results.values()))
    return results


def validate(reports,levels):
    expected = {key:value for key,value in PINS.items() if levels or key!='levels'}
    hashes = {key:digest(data) for key,data in reports.items()}
    assert hashes==expected,{key:h for key,h in hashes.items() if h!=expected.get(key)}
    for key,data in reports.items():
        assert all(data[k] is v for k,v in STATUS.items())
        if key!='junction':
            assert data['builds']==list(pair.ORDER)
    return hashes


def summary(timer,rows,levels):
    assert len(rows)==len(pair.ORDER) and all(v==rows[0] for v in rows)
    first,pcs = rows[0]
    assert set(first)==set(modules(levels))
    assert sorted(set().union(*(p for data,p in first.values())))==pcs
    reports = dict(timer=timer,junction=wait_junction.bounds())
    for key,module in modules(levels).items():
        sample,sites = first[key]
        row = dict(**STATUS,builds=list(pair.ORDER),perImage=sample,distinctFetchedAddresses=len(sites))
        if key not in ('bridge','prior'):
            row['proof'] = module.bounds()
        if key in ('clamp','pulse','cadence','bridge','prior','levels'):
            row['prepared'] = True
        if key in ('levels','prior'):
            row['firstGapOnly'] = True
        if key=='levels':
            row['continuousModifiedRun'] = False
        if key=='earlier':
            row['regularWaits'] = True
        reports[key] = row
    reports['direct'] = wait_close.combine(timer,reports['settle'])
    pins = validate(reports,levels)
    prior = first['prior'][0]
    losses = sum(len(r['dropped']) for r in prior['rows'])
    assert (prior['cases'],losses)==(80,22)
    result = reports['junction']
    cases = result['cases']
    assert cases==[(k,n) for k,options in reports['release']['proof']['remaining'].items()
                   for n,index in options]
    assert len(cases)==3 and result['correctionOnly']==reports['debt']['proof']
    assert len(first['bridge'][0]['foreground']['gaps'])==9
    if levels:
        assert first['levels'][0]['originalDrops']==losses
    return dict(**STATUS,builds=list(pair.ORDER),checks=pins,levels=levels,
                sharedImageAddresses=len(pcs),graphAddresses=timer['distinctFetchedAddresses'],
                entryCases=cases,excludedUnderConditions=len(cases),priorCases=prior['cases'],
                priorLosses=losses,modelLossReproduced=True,unconditionalPairReduction=0)


def check(root,*paths,jobs=4,levels=False):
    if not __debug__ or len(paths)!=4 or not 1<=jobs<=4:
        raise ValueError('Active assertions, four images and one to four workers required')
    timer = wait_return.check(root,*paths,jobs=jobs)
    assert digest(timer)==PINS['timer']
    rows = pair.collect(root,*paths,jobs=jobs,evaluate=partial(evaluate,levels=levels))
    return summary(timer,rows,levels)


INPUTS = dict(
    history='2874dbd6dcd4a3bcb2642df0abd917084063506bc5911126d903575945fb67b3',
    levels='fb4e5f6e7d46df705c7df526de9cc1f36b94cba6b73e5001aacdda1168ce1ff9')
LIMIT = '0b0e431840ec957ee88e1a78f3e5403102a8161ddb3b3ef49e5991c22b7c906f'
SUFFIX = 'c5eaf331bcb9edcbf064294ff42cbe5b49f14855e76522618a965102a68f3bd0'


def read_report(path,key):
    from hashlib import sha256
    raw = Path(path).read_bytes()
    if sha256(raw).hexdigest()!=INPUTS[key]:
        raise ValueError(f'Unexpected {key} report')
    result = json.loads(raw)
    assert result['builds']==list(pair.ORDER) and result['modelLossReproduced']
    assert all(result[k] is v for k,v in STATUS.items())
    return result


def finish(root,*paths,jobs=4,history,levels):
    """Reuse only exact archived outputs. Execute the RX comparison afresh."""
    if not __debug__ or len(paths)!=4 or not 1<=jobs<=4:
        raise ValueError('Active assertions, four images and one to four workers required')
    from joint import wait_limit, wait_suffix
    old = read_report(history,'history')
    current = read_report(levels,'levels')
    assert current['levels'] and current['checks']==PINS
    for name in ('prior','bridge'):
        assert old['checks'][name]==current['checks'][name]
    limit = wait_limit.bounds()
    assert digest(limit)==LIMIT
    rx = wait_suffix.check(root,*paths,jobs=jobs)
    assert digest(rx)==SUFFIX and rx['fifthStartObserved'] and not rx['fifthComplete']
    per = rx['perImage']
    assert per['originalByOccupancy']=={2:58,3:current['priorLosses']}
    assert sum(per['originalByOccupancy'].values())==current['priorCases']
    assert per['changedWithOne']==sum(per['changedByLag'])==2520
    return dict(**STATUS,builds=list(pair.ORDER),inputs=INPUTS,limit=LIMIT,suffix=SUFFIX,
                beforeReleaseMargin=limit['margin'],afterReleaseMargin=limit['afterRelease']['reuse']['one'],
                entryCases=current['entryCases'],excludedUnderConditions=current['excludedUnderConditions'],
                originalByOccupancy=per['originalByOccupancy'],changedWithOne=per['changedWithOne'],
                modelLossReproduced=True,unconditionalPairReduction=0,fifthStartObserved=True,
                fifthComplete=False)


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('source')
    parser.add_argument('images',nargs=4,metavar='ZIP')
    parser.add_argument('--jobs',type=int,default=4)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--finish',nargs=2,metavar=('HISTORY','LEVELS'))
    mode.add_argument('--levels',action='store_true',help='Include the slower prepared phase sweep')
    args = parser.parse_args()
    if args.finish:
        result = finish(args.source,*args.images,jobs=args.jobs,history=args.finish[0],levels=args.finish[1])
    else:
        result = check(args.source,*args.images,jobs=args.jobs,levels=args.levels)
    print(json.dumps(result,sort_keys=True))
