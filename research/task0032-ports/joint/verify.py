"""One X44 RX run including the small incremental checks. See verification.md."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import finish, recheck

RESULT = '754b77caab553ade7935c6fe388dacf0fe178d92cc37b053796f0ad4bd66d8fa'


def checked(raw,scripts):
    if sha256(raw).hexdigest()!=RESULT:
        raise ValueError('Unreviewed or modified RX supplement')
    report = json.loads(raw)
    if report['scripts']!=scripts or report['joint']!=recheck.RESULT or report['baseline']!=recheck.BASE:
        raise ValueError('Different checks or inputs')
    if any(report[k] is not False for k in ('releaseProof','runHistory','physicalAcceptance')):
        raise ValueError('Unexpected proof scope')
    return report


def verify(root,observer,arduino,native,directory,reference,*,jobs=4,refresh=False):
    if not __debug__ or not 1<=jobs<=12:
        raise ValueError('Run with assertions enabled and 1 to 12 workers')
    inputs = root,observer,arduino,native,directory
    scripts = finish.sources()
    finish.ages.spacing.interval.sources(root)
    core,known = recheck.replay(*inputs,reference,jobs=jobs,refresh=refresh)
    path = directory/(RESULT+'.supplement.json')
    hit = path.exists() and not refresh
    if hit:
        if path.stat().st_size>1<<20:
            raise ValueError('Oversized RX supplement')
        raw = path.read_bytes()
    else:
        if known:
            # The derived joint report can outlive its local .rx input.
            recheck.cache.prepare(root,observer,arduino,directory)
        result = finish.run(*inputs,core,jobs)
        raw = recheck.cache.encode(result)+b'\n'
    data = checked(raw,scripts)
    finish.ages.spacing.interval.sources(root)
    if scripts!=finish.sources() or (not hit and recheck.replay(*inputs,reference,jobs=jobs)[0]!=core):
        raise ValueError('Inputs changed during verification')
    if not hit:
        recheck.cache.atomic(path,raw)
    for row in data['models']:
        if row['model'][-1]==1:
            print('REMAINING',*row['model'],row['regular']['open'],row['conditionalZ15']['open'])
    print('RX_REPORT',RESULT,'jointCached',known,'supplementCached',hit,'releaseProof=False')
    return raw


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    names = ('source','observer','arduino','native','cache','reference')
    for key in names:
        parser.add_argument(key,type=Path)
    parser.add_argument('--report',type=Path,required=True)
    parser.add_argument('--jobs',type=int,default=4)
    parser.add_argument('--refresh',action='store_true')
    args = parser.parse_args()
    paths = [getattr(args,n).resolve() for n in names]
    dest = args.report.resolve()
    if dest in paths or dest.suffix!='.json' or dest.is_relative_to(paths[4]):
        parser.error('Choose a separate .json output outside the cache')
    raw = verify(*paths,jobs=args.jobs,refresh=args.refresh)
    recheck.cache.atomic(dest,raw)


if __name__=='__main__':
    main()
