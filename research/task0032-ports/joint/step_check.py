"""Reproduce the X44 heater, occupancy and motion results on checked inputs."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import step_motion as motion

d = motion.d
require = d.require
RESULT = '306508646a6aa87415a54cea7652210055522db1efea41c6da712360ee2d05cd'
DATE_RESULT = 'fd488ebaa29f340be982da4740fc802f52af244db36c1610601190888202dbc1'
TRANSFER = '0e9cd8d700dc90637ca4234a4c99c5031b196a85fbb8dcb505c6ab5552b08945'


WRAPPERS = {
    'accept.py':'d4882a98b2ee910508661d9a272bf5c6620d4af881e7bbef9e833644eec6f014',
    'apply_date.py':'e0e219f5b16bbd8ce0baf951ebd9884e6a092be39fc7f581ddf58774474b3185',
}


def verify_wrappers():
    # The runners themselves do not appear in their own result manifests.
    for name,digest in WRAPPERS.items():
        require(sha256((motion.HERE/name).read_bytes()).hexdigest()==digest,
                'Changed verification script '+name)


def checked(raw,scripts):
    require(sha256(raw).hexdigest()==RESULT,'Unexpected Z age or E capacity result')
    data = json.loads(raw)
    require(data['scripts']==scripts and data['parent']==d.RESULT and
            data['limits']==motion.limits() and data['linked']==motion.fault.limits(),
            'Changed linked inputs or parent')
    require([tuple(m['model']) for m in data['models']]==sorted(k for k in d.cache.CASES if k[2]==1)
            and all(data[k] is True for k in ('conditional','firstGapOnly','independentChecks'))
            and all(data[k] is False for k in ('releaseProof','runHistory','physicalAcceptance','firstReady')),
            'Different models or scope')
    return data


def accept(*paths,jobs=4,refresh=False):
    if not __debug__ or not 1<=jobs<=12:
        raise ValueError('Run with assertions enabled and 1 to 12 workers')
    verify_wrappers()
    path = paths[4]/(RESULT+'.active.json')
    scripts = motion.sources()
    hit = path.exists() and not refresh
    if hit:
        d.accept(*paths,jobs=jobs)
        require(path.stat().st_size<=1<<20,'Oversized motion report')
        raw = path.read_bytes()
    else:
        raw = motion.compute(*paths,jobs=jobs,refresh=refresh)
    verify_wrappers()
    checked(raw,scripts)
    require(scripts==motion.sources(),'Changed motion checks')
    if not hit:
        d.cache.atomic(path,raw)
    print('STEP_ACTIVE_CHECK',RESULT,'cached',hit,'releaseProof=False')
    return raw


def merge(parent,data):
    require(sha256(d.cache.encode(parent)+b'\n').hexdigest()==TRANSFER,
            'Different static X44 transfer')
    require(parent['warmResult']==data['parent']==d.RESULT and len(data['models'])==4,
            'Different prior or missing model')
    rows = []
    for m,ref in zip(data['models'],parent['warm'],strict=True):
        require(m['model']==ref['model'],'Inconsistent motion model order')
        entry = dict(model=m['model'])
        for label in motion.p.e.pending.LABELS:
            require(m[label]['prior']==ref[label],'Unmatched warm counts')
            entry[label] = {k:m[label][k] for k in ('ageAndCapacity','plusClear')}
        rows.append(entry)
    return parent|dict(motion=rows,motionResult=RESULT,previousStepTransfer=TRANSFER)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('source','observer','arduino','native','cache','reference'):
        parser.add_argument(key,type=Path)
    parser.add_argument('--date-pair',nargs=2,type=Path,metavar=('CURRENT','ARDUINO_3000'))
    parser.add_argument('--jobs',type=int,default=4)
    parser.add_argument('--refresh',action='store_true')
    parser.add_argument('--report',type=Path,required=True)
    args = parser.parse_args()
    paths = [getattr(args,n).resolve() for n in ('source','observer','arduino','native','cache','reference')]
    dates = [p.resolve() for p in args.date_pair or []]
    dest = args.report.resolve()
    if dest in paths+dates or dest.suffix!='.json' or dest.is_relative_to(paths[4]):
        parser.error('Choose a separate .json output outside the cache')
    raw = accept(*paths,jobs=args.jobs,refresh=args.refresh)
    if dates:
        parent = d.check(*paths,*dates,jobs=args.jobs,review=True)
        result = merge(parent,checked(raw,motion.sources()))
        raw = d.cache.encode(result)+b'\n'
        require(sha256(raw).hexdigest()==DATE_RESULT,'Unexpected static RX projection')
        print('STEP_STATIC_3000',DATE_RESULT,'releaseProof=False')
    verify_wrappers()
    d.cache.atomic(dest,raw)


if __name__=='__main__':
    main()
