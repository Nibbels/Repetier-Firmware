"""Recheck the joint X44 model or reuse its exact reviewed result locally."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import run as joint

cache = joint.cache
BASE = 'a44f0c89ccecfd1a75c7f3e93e8939432b044d68c2e784f8f4f0aba5de2e3599'
RESULT = '844b38a835c30a03cb4e68774253ad66cf22ea74f9167e363965e25e01f53b50'
FIELDS = ('schema','base','linked','scripts','models','calibration',
          'independentChecks','releaseProof','runHistory')


def core(data):
    """Project a verified report to the original RX input. Never reuse transfer claims."""
    raw = cache.encode({k:data[k] for k in FIELDS} | dict(transfer=None))+b'\n'
    if sha256(raw).hexdigest()!=BASE:
        raise ValueError('RX report differs from the verified reference')
    return raw


def verify(raw,scripts):
    if sha256(raw).hexdigest()!=RESULT:
        raise ValueError('unreviewed or modified joint result')
    data = json.loads(raw)
    if data['scripts']!=scripts or data['inputs']!=[*joint.txring.inv.DURABLE,BASE]:
        raise ValueError('different scripts or archives')
    if not data['jointOrderChecks'] or any(data[k] for k in ('releaseProof','runHistory','physicalAcceptance')):
        raise ValueError('unexpected scope')
    return data


def replay(root,observer,arduino,native,directory,report,*,jobs=4,refresh=False):
    if not __debug__ or not 1<=jobs<=12:
        raise ValueError('Run with assertions enabled and 1 to 12 workers')
    def inputs():
        if tuple(map(joint.digest,(arduino,native)))!=joint.txring.inv.DURABLE:
            raise ValueError('Expected Arduino #2995 followed by Native #1431')
        binding = cache.inputs(root,observer,arduino)
        data = json.loads(report.read_bytes())
        raw = core(data)
        if data['base']!=binding or data['linked']!=joint.base.audit.key(binding):
            raise ValueError('Changed base checks, environment or checkout')
        if data['scripts']!=joint.base.fingerprints():
            raise ValueError('Changed RX analysis')
        return raw,joint.sources()

    raw,scripts = inputs()
    directory.mkdir(parents=True,exist_ok=True)
    path = directory/(RESULT+'.joint.json')
    reused = path.exists() and not refresh
    if reused:
        if path.stat().st_size>1<<20:
            raise ValueError('oversized joint result')
        output = path.read_bytes()
    else:
        with tempfile.TemporaryDirectory() as tmp:
            reference = Path(tmp)/'rx.json'
            reference.write_bytes(raw)
            result = joint.run(root,observer,arduino,native,directory,reference,jobs)
        output = cache.encode(result)+b'\n'
    verify(output,scripts)
    if (raw,scripts)!=inputs():
        raise ValueError('Inputs changed during verification')
    if not reused:
        cache.atomic(path,output)
    return output,reused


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
    if dest in paths or dest.suffix!='.json' or dest==paths[4]/(RESULT+'.joint.json'):
        parser.error('Choose a separate .json output')
    raw,reused = replay(*paths,jobs=args.jobs,refresh=args.refresh)
    cache.atomic(dest,raw)
    print('JOINT_REPORT',RESULT,'reused',reused,'releaseProof=False')


if __name__=='__main__':
    main()
