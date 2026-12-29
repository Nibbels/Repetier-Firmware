"""Bind the static progress report to the reviewed X44 #3000 date change only."""
import argparse
from hashlib import sha256
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import accept, transfer

PARENT = 'aa462c4819fa9501e2ed8a009e9f6cde9dcce0b2a4e147ad016e31615d84342a'
cache = accept.p.cache


def check(source,observer,arduino,native,directory,report,current,candidate,*,jobs=4,review=False):
    inputs = source,observer,arduino,native,directory,report
    prior = transfer.check(*inputs,current,candidate,jobs=jobs,review=review)
    transfer.require(sha256(cache.encode(prior)+b'\n').hexdigest()==PARENT,
                     'Different X44 transfer or scope')
    raw = accept.accept(*inputs,jobs=jobs)
    data = accept.checked(raw,accept.p.sources())
    transfer.require(transfer.inputs(source,current,arduino,candidate,report)==prior['delta'],
                     'Changed date inputs')
    cases = []
    for old,new in zip(prior['models'],data['models'],strict=True):
        transfer.require(old['model']==new['model'],'Inconsistent model order')
        entry = dict(model=new['model'])
        for label in accept.p.e.pending.LABELS:
            transfer.require(new[label]['priorOpen']==old[label],'Inconsistent open pairs')
            entry[label] = new[label]['open']
        cases.append(entry)
    return prior|dict(models=cases,progress=accept.RESULT,previousTransfer=PARENT)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    names = ('source','observer','arduino','native','cache','reference','current','candidate')
    for key in names:
        parser.add_argument(key,type=Path)
    parser.add_argument('--report',type=Path,required=True)
    parser.add_argument('--jobs',type=int,default=4)
    parser.add_argument('--review-delta',action='store_true')
    args = parser.parse_args()
    paths = [getattr(args,n).resolve() for n in names]
    dest = args.report.resolve()
    if dest in paths or dest.suffix!='.json' or dest.is_relative_to(paths[4]):
        parser.error('Choose a separate .json output outside the cache')
    result = check(*paths,jobs=args.jobs,review=args.review_delta)
    raw = cache.encode(result)+b'\n'
    cache.atomic(dest,raw)
    print('X44_PROGRESS_3000',sha256(raw).hexdigest(),'releaseProof=False')


if __name__=='__main__':
    main()
