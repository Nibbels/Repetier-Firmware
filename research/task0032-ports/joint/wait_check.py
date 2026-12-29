"""Checked X44 actual-wait results, with optional static Arduino #3000 transfer."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_run as run

require,cache = run.require,run.p.cache
RESULT = '7b67f4955a56dbad91fb8fde69217ea77246c18f27cb6c7118f26e804d6e34b0'
DATE = '2c9402a5b38b0bad27070835c29727c83a7b424f47f3b70cbae10f06d7a43254'


def checked(raw,parent,progress):
    require(sha256(raw).hexdigest()==RESULT,'Unexpected actual wait result')
    data = json.loads(raw)
    require(data['scripts']==run.sources() and data['parent']==run.queue.RESULT and
            data['progress']==run.PARENT.RESULT,'Different wait scripts or input reports')
    require(all(data[k] is True for k in ('conditional','firstGapOnly','independentChecks')) and
            all(data[k] is False for k in ('releaseProof','runHistory','physicalAcceptance')),
            'Different wait scope')
    require(data['pulse']==run.wait_window.pulse() and
            data['prefix']==run.wait_window.prefix(data['linked']['prefix']) and
            data['states']==4194304,'Different prefix or timer state count')
    bounds = {k:v['bounds'] for k,v in data['broad'].items()}
    require(data['models']==run.wait_window.combine(progress,data['grants'],bounds,parent),
            'Changed wait inputs or coverage')
    return data


def accept(*paths,jobs=4,refresh=False):
    require(__debug__ and 1<=jobs<=12,'Use active assertions and 1 to 12 workers')
    path = paths[4]/(RESULT+'.wait.json')
    hit = path.exists() and not refresh
    if hit:
        require(path.stat().st_size<=1<<20,'Oversized wait report')
        raw = path.read_bytes()
    else:
        raw = run.compute(*paths,jobs=jobs,refresh=refresh)
    data = checked(raw,*run.inputs(paths,jobs))
    if not hit:
        cache.atomic(path,raw)
    print('WAIT_CHECK',RESULT,'cached',hit,'releaseProof=False')
    return raw,data


def merge(previous,data,current):
    require(sha256(previous).hexdigest()==run.queue.DATE,'Unexpected queue transfer')
    earlier = json.loads(previous)
    require(data['scripts']==run.sources() and
            cache.encode(data['profile'])==cache.encode(run.profiles(current)),
            'Changed wait checks, timer model or BedMesh profile')
    require([m['model'] for m in earlier['queue']]==[m['model'] for m in data['models']],
            'Different wait models')
    return cache.encode(earlier|dict(previousQueueTransfer=run.queue.DATE,waitResult=RESULT,
                                     actualWait=data))+b'\n'


def transfer(*paths,dates,jobs=4,refresh=False):
    raw,data = accept(*paths,jobs=jobs,refresh=refresh)
    if dates:
        earlier = run.queue.transfer(*paths,dates=dates,jobs=jobs)
        raw = merge(earlier,data,dates[0])
        require(sha256(raw).hexdigest()==DATE,'Unexpected static wait projection')
        print('WAIT_STATIC_3000',DATE,'releaseProof=False')
    return raw


def main(method=transfer):
    parser = argparse.ArgumentParser(description=method.__doc__ or __doc__)
    names = ('source','observer','arduino','native','cache','reference')
    for key in names:
        parser.add_argument(key,type=Path)
    parser.add_argument('--date-pair',nargs=2,type=Path,metavar=('CURRENT','ARDUINO_3000'))
    parser.add_argument('--jobs',type=int,default=4,choices=range(1,13))
    parser.add_argument('--refresh',action='store_true')
    parser.add_argument('--report',type=Path,required=True)
    args = parser.parse_args()
    paths = [getattr(args,n).resolve() for n in names]
    dates = [p.resolve() for p in args.date_pair or []]
    dest = args.report.resolve()
    if dest in paths+dates or dest.suffix!='.json' or dest.is_relative_to(paths[4]):
        parser.error('Choose a separate .json output outside the cache')
    result = method(*paths,dates=dates,jobs=args.jobs,refresh=args.refresh)
    cache.atomic(dest,result)


if __name__=='__main__':
    main()
