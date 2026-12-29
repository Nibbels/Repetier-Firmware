"""X44 #2995, validate the full input chain before using the local progress report."""
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import progress as p

RESULT = '26e731864c8fda6edc32a1d8c4ba4e7a7744ce6a7ebd1c22116a8a35de167d34'


def checked(raw,scripts):
    if sha256(raw).hexdigest()!=RESULT:
        raise ValueError('Unreviewed or modified progress report')
    data = json.loads(raw)
    if (data['scripts']!=scripts or data['continuation']!=p.replay.RESULT or
            data['projection']!=p.resume.DIGEST):
        raise ValueError('Different checks, parent or open phases')
    if ([tuple(m['model']) for m in data['models']]!=sorted(p.cache.CASES) or
            any(data[k] is not True for k in ('conditional','firstGapOnly','independentChecks')) or
            any(data[k] is not False for k in ('physicalAcceptance','releaseProof','runHistory'))):
        raise ValueError('Different models or scope')
    p.validate(data['linked'])
    return data


def accept(root,observer,arduino,native,directory,reference,*,jobs=4,refresh=False):
    if not __debug__ or not 1<=jobs<=12:
        raise ValueError('Run with assertions enabled and 1 to 12 workers')
    inputs = root,observer,arduino,native,directory,reference
    path = directory/(RESULT+'.progress.json')
    scripts = p.sources()
    hit = path.exists() and not refresh
    if hit:
        p.replay.replay(*inputs,jobs=jobs)
        if path.stat().st_size>1<<20:
            raise ValueError('Oversized progress report')
        raw = path.read_bytes()
    else:
        raw = p.compute(*inputs,jobs=jobs,refresh=refresh)
    report = checked(raw,scripts)
    if scripts!=p.sources():
        raise ValueError('Checks changed during verification')
    if not hit:
        p.cache.atomic(path,raw)
    for row in report['models']:
        if row['model'][-1]==1:
            print('PROGRESS',*row['model'],row['regular']['open'],row['conditionalZ15']['open'])
    print('RX_PROGRESS',RESULT,'cached',hit,'releaseProof=False')
    return raw


if __name__=='__main__':
    p.e.main(accept)
