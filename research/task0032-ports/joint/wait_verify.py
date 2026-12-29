"""X44 #2995, checked terminal paths and optional static Arduino #3000 transfer."""
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_finish as run

require,cache,parent = run.require,run.cache,run.parent
RESULT = 'd5608c7ef5388481183e9c4e5abedfe702c38316fc8796f8007b351107bb77f7'
DATE = '350485a54d6cea4cf967836de46a487444829d18bebed126ec680b5a753c449f'


def checked(raw,prior):
    require(sha256(raw).hexdigest()==RESULT,'Unexpected terminal report')
    data = json.loads(raw)
    require(data['scripts']==run.sources() and data['parent']==parent.RESULT,
            'Different terminal scripts or parent')
    require(all(data[k] is True for k in ('conditional','firstGapOnly')) and
            all(data[k] is False for k in ('releaseProof','runHistory','physicalAcceptance')),
            'Different terminal scope')
    require(data['coverage']==run.coverage(prior,data['cases']),'Different terminal coverage')
    return data


def accept(*paths,jobs=4,refresh=False):
    require(__debug__ and 1<=jobs<=12,'Use active assertions and 1 to 12 workers')
    path = paths[4]/(RESULT+'.terminal.json')
    hit = path.exists() and not refresh
    if hit:
        require(path.stat().st_size<=1<<20,'Oversized terminal report')
        raw = path.read_bytes()
    else:
        raw = run.compute(*paths,jobs=jobs,refresh=refresh)
    data = checked(raw,parent.accept(*paths,jobs=jobs)[1])
    if not hit:
        cache.atomic(path,raw)
    print('WAIT_TERMINAL_CHECK',RESULT,'cached',hit,'releaseProof=False')
    return raw,data


def merge(previous,data):
    require(sha256(previous).hexdigest()==parent.DATE,'Unexpected wait transfer')
    earlier = json.loads(previous)
    require(data['scripts']==run.sources() and
            data['coverage']==run.coverage(earlier['actualWait'],data['cases']),
            'Different terminal transfer inputs')
    return cache.encode(earlier|dict(previousWaitTransfer=parent.DATE,terminalResult=RESULT,
                                     terminal=data))+b'\n'


def transfer(*paths,dates,jobs=4,refresh=False):
    """Check all five X44 waiting faults, optionally verify the #3000 date change."""
    raw,data = accept(*paths,jobs=jobs,refresh=refresh)
    if dates:
        earlier = parent.transfer(*paths,dates=dates,jobs=jobs)
        raw = merge(earlier,data)
        require(sha256(raw).hexdigest()==DATE,'Unexpected static terminal projection')
        print('WAIT_TERMINAL_STATIC_3000',DATE,'releaseProof=False')
    return raw


if __name__=='__main__':
    parent.main(transfer)
