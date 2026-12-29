"""Recheck the X44 inputs before reusing the local heater-pair result."""
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import step_run as run

RESULT = '777046311079b01f44ffcf43cc81aa84bd89a00ddfe9a8a6a5450bd3d5ac439a'


def checked(raw,scripts):
    if sha256(raw).hexdigest()!=RESULT:
        raise ValueError('Different step result')
    data = json.loads(raw)
    if (data['scripts']!=scripts or data['progress']!=run.accept.RESULT or
            data['projection']!=run.p.resume.DIGEST or data['pair']!=list(map(hex,run.KEY))):
        raise ValueError('Different step checks, masks, parent or pair')
    if ([tuple(m['model']) for m in data['models']]!=sorted(k for k in run.p.cache.CASES if k[2]==1)
            or any(data[k] is not True for k in ('conditional','firstGapOnly','independentChecks'))
            or any(data[k] is not False for k in ('physicalAcceptance','releaseProof','runHistory'))):
        raise ValueError('Different step models or scope')
    run.validate(data['linked'])
    return data


def accept(*paths,jobs=4,refresh=False):
    if not __debug__ or not 1<=jobs<=12:
        raise ValueError('Run with assertions enabled and 1 to 12 workers')
    run.support(paths[0])
    path = paths[4]/(RESULT+'.step.json')
    scripts = run.sources()
    hit = path.exists() and not refresh
    if hit:
        run.accept.accept(*paths,jobs=jobs)
        if path.stat().st_size>1<<20:
            raise ValueError('Oversized step report')
        raw = path.read_bytes()
    else:
        raw = run.compute(*paths,jobs=jobs,refresh=refresh)
    checked(raw,scripts)
    run.support(paths[0])
    if scripts!=run.sources():
        raise ValueError('Changed step inputs')
    if not hit:
        run.p.cache.atomic(path,raw)
    print('STEP_CHECK',RESULT,'cached',hit,'releaseProof=False')
    return raw


if __name__=='__main__':
    run.p.e.main(accept)
