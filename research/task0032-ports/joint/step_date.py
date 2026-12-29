"""Rebind conditional static first-ready and warm RX results to X44 Arduino #3000."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import apply_date, step_replay as e

PARENT = '9cabcce6d0ce95eb986ab4dba5188f76257137d4a4433efa20b922d196684df1'
RESULT = '58690901fcb133c8a26c29ddf8ae92e8ec6aba76e804d48558dcd0f083457abd'
transfer,cache = apply_date.transfer,e.p.cache
require = transfer.require


def checked(raw,scripts):
    require(sha256(raw).hexdigest()==RESULT,'Unexpected arbitrary-offer result')
    data = json.loads(raw)
    require(data['scripts']==scripts and data['linked']==e.RESULT and
            data['parent']==e.r.accept.RESULT and data['clock']==e.step_any.clock(),
            'Changed parent or checks')
    require([tuple(m['model']) for m in data['models']]==sorted(k for k in cache.CASES if k[2]==1)
            and all(data[k] is True for k in ('conditional','firstGapOnly','independentChecks'))
            and all(data[k] is False for k in ('releaseProof','runHistory','physicalAcceptance','firstReady')),
            'Different models or scope')
    return data


def accept(*paths,jobs=4,refresh=False):
    if not __debug__ or not 1<=jobs<=12:
        raise ValueError('Run with assertions enabled and 1 to 12 workers')
    path = paths[4]/(RESULT+'.warm.json')
    scripts = e.sources()
    hit = path.exists() and not refresh
    if hit:
        e.first(*paths,jobs=jobs)
        require(path.stat().st_size<=1<<20,'Oversized warm report')
        raw = path.read_bytes()
    else:
        raw = e.compute(*paths,jobs=jobs,refresh=refresh)
    checked(raw,scripts)
    require(scripts==e.sources(),'Changed warm checks')
    if not hit:
        cache.atomic(path,raw)
    print('STEP_WARM',RESULT,'cached',hit,'releaseProof=False')
    return raw


def merge(parent,warm,first):
    """Do not replace an earlier model with a strictly narrower model."""
    require(sha256(cache.encode(parent)+b'\n').hexdigest()==PARENT,'Different previous transfer')
    require(parent['progress']==warm['parent']==e.r.accept.RESULT and
            warm['linked']==e.RESULT and first['parent']==e.c.step_accept.RESULT,
            'Inconsistent source reports')
    originals = [m for m in parent['models'] if m['model'][2]==1]
    require(len(originals)==4 and len(first['models'])==2,'Missing transfer model')
    rows = []
    for m,ref in zip(warm['models'],originals,strict=True):
        require(m['model']==ref['model'],'Different arbitrary offer')
        row = dict(model=m['model'])
        for label in e.p.e.pending.LABELS:
            require(m[label]['prior']==ref[label],'Mismatched prior count')
            row[label] = m[label]['open']
        rows.append(row)
    offers = []
    for m,key in zip(first['models'],e.MODELS,strict=True):
        require(m['model']==key,'Different first-ready scope')
        row = dict(model=key)
        for label in e.p.e.pending.LABELS:
            row[label] = [{k:v for k,v in a.items() if k!='pairs'} for a in m[label]['ages']]
        offers.append(row)
    return parent|dict(warm=rows,firstReady=offers,previousProgressTransfer=PARENT,
                       warmResult=RESULT,firstResult=e.RESULT,staticRxOnly=True)


def check(source,observer,arduino,native,directory,report,current,candidate,*,jobs=4,review=False):
    paths = source,observer,arduino,native,directory,report
    parent = apply_date.check(*paths,current,candidate,jobs=jobs,review=review)
    warm = checked(accept(*paths,jobs=jobs),e.sources())
    first = e.checked(e.first(*paths,jobs=jobs),e.c.sources())
    require(transfer.inputs(source,current,arduino,candidate,report)==parent['delta'],
            'Changed date inputs')
    return merge(parent,warm,first)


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
    print('X44_STEP_3000',sha256(raw).hexdigest(),'releaseProof=False')


if __name__=='__main__':
    main()
