"""Reproduce the X44 continuation or validate the exact reviewed result locally."""
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import extend

RESULT = 'bfbd9ebcccca89ee76fb5a1cd08dc1c51260e627fbbb0143a661d90c3de6bbeb'
cache = extend.cache


def checked(raw,scripts):
    if sha256(raw).hexdigest()!=RESULT:
        raise ValueError('Unreviewed or modified continuation')
    result = json.loads(raw)
    if (result['scripts']!=scripts or result['checkpoint']!=extend.pending.DIGEST or
            result['supplement']!=extend.verify.RESULT):
        raise ValueError('Different checks or inputs')
    if ([tuple(r['model']) for r in result['models']]!=sorted(cache.CASES) or
            any(result[k] is not True for k in ('conditional','independentChecks','firstGapOnly')) or
            any(result[k] is not False for k in ('releaseProof','runHistory','physicalAcceptance'))):
        raise ValueError('Unexpected proof scope')
    return result


def replay(root,observer,arduino,native,directory,reference,*,jobs=4,refresh=False):
    if not __debug__ or not 1<=jobs<=12:
        raise ValueError('Run with assertions enabled and 1 to 12 workers')
    inputs = root,observer,arduino,native,directory,reference
    path = directory/(RESULT+'.continuation.json')
    scripts = extend.sources()
    hit = path.exists() and not refresh
    if hit:
        extend.pending.prepare(*inputs,jobs=jobs)
        if path.stat().st_size>1<<20:
            raise ValueError('Oversized continuation')
        raw = path.read_bytes()
    else:
        raw = extend.compute(*inputs,jobs=jobs,refresh=refresh)
    report = checked(raw,scripts)
    if scripts!=extend.sources():
        raise ValueError('Scripts changed during verification')
    if not hit:
        cache.atomic(path,raw)
    for row in report['models']:
        if row['model'][-1]==1:
            print('CONTINUATION',*row['model'],row['regular']['open'],row['conditionalZ15']['open'])
    print('RX_CONTINUATION',RESULT,'cached',hit,'releaseProof=False')
    return raw


if __name__=='__main__':
    extend.main(replay)
