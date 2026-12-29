"""Rebind only conditional X44 timing results to the reviewed Arduino #3000 image."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import replay

run = replay.extend.run
transfer = run.base.date_transfer
builds = transfer.builds
require = builds.require

CANDIDATE = 'c48c392c0f0d8cd2fa074e57079126c48d5ed70c'
REPORT = '28906899496ddd7da5bd9a426ad439a5dba1ffb1b7f69c20994dac62ec4bd8d3'
TREE = '538217bce4679ced12457f3b4cce7d0ae25956a5'
CONTENT = '435173290d4ddf874fbe5aeb04e8c19dab8abf969433aa402f315cd0a5b3c095'


def sources(path,commit):
    def git(*args):
        return subprocess.check_output(['git',*args],cwd=path,text=True).strip()
    require(git('rev-parse','HEAD')==commit and git('rev-parse','HEAD:Repetier')==TREE,
            'Different source tree or revision')
    folder = path/'Repetier'
    require(not folder.is_symlink(),'Expected firmware folder')
    files = {}
    for p in folder.rglob('*'):
        require(not p.is_symlink(),'Unexpected source link')
        if not p.is_dir():
            require(p.is_file(),'Not a source file')
            files[p.relative_to(path).as_posix()] = run.digest(p)
    require(len(files)==204 and builds.fingerprint(files)==CONTENT,'Changed firmware files')


def compare(a,b):
    require(a.text_size==b.text_size==247316 and len(a.flash)==len(b.flash)==247996,
            'Changed linked region')
    require(a.symbols==b.symbols,'Changed symbols')
    require(a.flash[0x1191:0x1192]==b'7' and b.flash[0x1191:0x1192]==b'8' and
            a.flash[:0x1191]==b.flash[:0x1191] and a.flash[0x1192:]==b.flash[0x1192:],
            'Expected one M115 date digit')


def inputs(source,current,arduino,candidate,report,*,review=False):
    raw = report.read_bytes()
    require(sha256(raw).hexdigest()==REPORT,'Expected X44 verification of #3000 and #1436')
    checked = json.loads(raw)
    require(checked['integration']==checked['revision']==CANDIDATE and
            checked['independentChecks'] is True and not checked['runHistory'] and
            checked['releaseProof'] is False,'Different scope')
    replay.extend.recheck.core(checked)
    sources(source,replay.cache.SOURCE)
    sources(current,CANDIDATE)
    a,b = map(builds.inspect,(arduino,candidate))
    cmp = checked['transfer']
    delta = cmp['staticOnly']
    require(cmp['reference']==a.info and cmp['candidate']==b.info and
            b.info['archiveSha256']==delta['candidateArchive']==checked['archives'][0] and
            a.info['archiveSha256']==delta['referenceArchive']==replay.cache.ARCHIVE,
            'Unexpected archive pair')
    require(delta['staticRx'] is True and delta['runHistory'] is delta['releaseProof'] is False
            and cmp['reusable'] is False and delta['controls']==26 and
            delta['board']=='RF2000-X44' and delta['candidate']==3000,'Expected static date case')
    compare(a,b)
    if review:
        require(transfer.review(arduino,candidate)==delta,'Different date review')
    return delta


def check(source,observer,arduino,native,directory,report,current,candidate,*,jobs=4,review=False):
    if not __debug__ or not 1<=jobs<=12:
        raise ValueError('Run with assertions enabled and 1 to 12 workers')
    args = source,current,arduino,candidate,report
    delta = inputs(*args,review=review)
    raw = replay.replay(source,observer,arduino,native,directory,report,jobs=jobs)
    data = replay.checked(raw,replay.extend.sources())
    require(inputs(*args)==delta,'Changed date inputs')
    cases = [dict(model=m['model'],regular=m['regular']['open'],conditionalZ15=m['conditionalZ15']['open'])
             for m in data['models']]
    return dict(staticX44=True,conditional=True,firstGapOnly=True,continuation=replay.RESULT,
                sources=CONTENT,comparison=REPORT,delta=delta,models=cases,
                runHistory=False,releaseProof=False,physicalAcceptance=False,nativeTransfer=False)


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
    raw = replay.cache.encode(result)+b'\n'
    replay.cache.atomic(dest,raw)
    print('X44_STATIC_3000',sha256(raw).hexdigest(),'releaseProof=False')


if __name__=='__main__':
    main()
