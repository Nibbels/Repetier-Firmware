"""X44 #2995 queue and heater checks, optionally verify the #3000 date change."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import zqueue_run as run

s,d = run.step,run.d
require = d.require
DATE = '6f9abbcfd9860a0ba262b82739f5bef2ad08a1d4c7f4ed53bf66681a6fb5195c'
RESULT = 'f7d7684f2b1915ea24666e85b99da92ed85cb190dbca2bcfaf98a8cb19536b89'


def checked(raw,parents):
    require(sha256(raw).hexdigest()==RESULT,'Unexpected queue timing result')
    data = json.loads(raw)
    require(data['scripts']==run.sources() and data['parent']==s.RESULT and
            data['progress']==run.accept.RESULT and data['warm']==d.RESULT,
            'Different queue scripts or parent')
    require(data['models']==run.combine(*parents) and data['profile']['releaseProof'] is False
            and all(data[k] is True for k in ('conditional','firstGapOnly','independentChecks'))
            and all(data[k] is False for k in ('releaseProof','runHistory','physicalAcceptance')),
            'Different operating conditions')
    return data


def accept(*paths,jobs=4,refresh=False):
    path = paths[4]/(RESULT+'.queue.json')
    hit = path.exists() and not refresh
    if hit:
        require(path.stat().st_size<=1<<20,'Oversized queue report')
        raw = path.read_bytes()
    else:
        raw = run.compute(*paths,jobs=jobs,refresh=refresh)
    parents = run.inputs(paths,jobs)
    data = checked(raw,parents)
    if not hit:
        d.cache.atomic(path,raw)
    print('Z_QUEUE_CHECK',RESULT,'cached',hit,'releaseProof=False')
    return raw,data,parents[2]


def transfer(*paths,dates,jobs=4,refresh=False):
    raw,data,motion = accept(*paths,jobs=jobs,refresh=refresh)
    if dates:
        earlier = s.merge(d.check(*paths,*dates,jobs=jobs,review=True),motion)
        require(sha256(d.cache.encode(earlier)+b'\n').hexdigest()==s.DATE_RESULT,
                'Unexpected motion transfer')
        require(data['scripts']==run.sources() and run.sense.check(dates[0])==data['profile'],
                'Changed queue checks or Sense profile')
        require([m['model'] for m in earlier['motion']]==[m['model'] for m in data['models']],
                'Different queue models')
        out = earlier|dict(previousMotionTransfer=s.DATE_RESULT,queueResult=RESULT,
                           queue=data['models'],queueTiming=data['linked'],queueProfile=data['profile'])
        raw = d.cache.encode(out)+b'\n'
        require(sha256(raw).hexdigest()==DATE,'Unexpected static queue projection')
        print('Z_QUEUE_STATIC_3000',DATE,'releaseProof=False')
    return raw


def main():
    parser = argparse.ArgumentParser(description=__doc__)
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
    result = transfer(*paths,dates=dates,jobs=args.jobs,refresh=args.refresh)
    d.cache.atomic(dest,result)


if __name__=='__main__':
    main()
