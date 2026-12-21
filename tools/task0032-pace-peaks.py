"""Reproduce the two mixed RF1000 peak summaries and pair X edges by position.

Pass OLD_ROOT OLD_NATIVE_ZIP OLD_ZIP_SHA256 OLD_COMMIT and the four
matching arguments for the new build. Use one group and
--save FILE to store a single trace instead, then both
groups and --traces OLD_FILE NEW_FILE to reuse the private traces.
The native loader verifies the source manifest, ZIP and image. It uses
the archived symbol table and disassembly, never a rebuilt executable.
Widths and gaps are CPU cycles. Peaks are maxima of X intervals. The
local span includes both shoulders. Pair the first interval on each
plateau. A count difference alone does not measure a speed change.
"""
from argparse import ArgumentParser
from hashlib import sha256
import json
from math import ceil, sqrt
from pathlib import Path
import runpy
from statistics import mean, pstdev
import sys
from types import SimpleNamespace
from unittest.mock import patch
from zipfile import ZipFile


def source(group):
    root,archive,digest,commit=group
    args=SimpleNamespace(root=Path(root),archive=Path(archive),sha256=digest,commit=commit)
    load=runpy.run_path(str(Path(__file__).with_name('task0032-refill-trace.py')))['load']
    _,_,identity=load(args)
    script=args.root/'tools/task0044/task0044-step-variation.py'
    assert sha256(script.read_bytes()).hexdigest()=='867fee83de2056bbfd4beb293f5a10407a6d41103298d50b0518da2a28032907'
    return args.archive,runpy.run_path(str(script)),identity


def capture(path,script):
    linked=script['admission']['linked']

    def archived(src,board):
        assert src==path and board=='RF1000'
        return linked['Image'](src,board)

    with patch.dict(linked,image=archived):
        return script['acquire'](path,False)


def check(path,script,trace):
    with ZipFile(path) as archive:
        rows=[json.loads(line) for line in archive.read('task0044/mixed.txt').splitlines()
              if line.startswith(b'{')]
    assert len(rows)==2 and len(trace['published'])==rows[0]['moves']==1000
    assert len(trace['edges'])==9935 and script['analyse'](trace)==rows[1]
    distance=list(script['timed']['stimulus']('mixed',1000))[-1][1]
    lo,hi=(round(distance*f*152.38) for f in (0.1,0.9))
    edges=trace['edges'][lo:hi]
    times=[e[3] for e in edges]
    rates=[e[4] for e in edges]
    gaps=[b-a for a,b in zip(times,times[1:])]
    assert all(v>0 for v in gaps) and len(gaps)==rows[1]['intervals']
    peaks={i+1:max(gaps[i:j])-min(gaps[i:j]) for i,j in script['peaks'](gaps)}
    assert len(peaks)==rows[1]['peaks']
    return times,rates,gaps,peaks


def windows(times,k):
    spans=[b-a for a,b in zip(times,times[k:])]
    speeds=[16_000_000*k/(152.38*s) for s in spans]
    changes=[abs(a-b)/max(a,b) for a,b in zip(spans,spans[k:])]
    return dict(meanSpeed=mean(speeds),cv=pstdev(speeds)/mean(speeds),
                rms=sqrt(mean(r*r for r in changes)),maxChange=max(changes),
                p99=sorted(spans)[ceil(0.99*len(spans))-1],maximum=max(spans))


def compare(before,after):
    a,b=before,after
    assert len(a[0])==len(b[0])
    pairs=list(zip(a[2],b[2],strict=True))
    for label,(times,rates,gaps,peaks),other in [('old',a,b),('new',b,a)]:
        exclusive=[v for i,v in peaks.items() if i not in other[3]]
        yield dict(image=label,intervals=len(gaps),minimum=min(gaps),maximum=max(gaps),
                   peaks=len(peaks),small=sum(v<=4 for v in peaks.values()),
                   exclusive=len(exclusive),exclusiveSmall=sum(v<=4 for v in exclusive),
                   exclusiveMax=max(exclusive,default=0),
                   window={k:windows(times,k) for k in (1,8,16)})
    yield dict(rateChanges=sum(x!=y for x,y in zip(a[1],b[1],strict=True)),
               gapChanges=sum(x!=y for x,y in pairs),largestDelta=max(abs(x-y) for x,y in pairs),
               deltaTicks=sum(b[2])-sum(a[2]),commonPeaks=len(a[3].keys() & b[3].keys()),
               releaseProof=False)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    sys.dont_write_bytecode=True
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('inputs',nargs='+')
    parser.add_argument('--save',type=Path)
    parser.add_argument('--traces',type=Path,nargs=2)
    args=parser.parse_args()
    assert len(args.inputs)==(4 if args.save else 8)
    assert not (args.save and args.traces)
    results=[]
    for i in range(len(args.inputs)//4):
        path,script,identity=source(args.inputs[4*i:4*i+4])
        if args.traces:
            saved=json.loads(args.traces[i].read_text())
            assert saved['identity']==identity
            data=saved['trace']
        else:
            data=capture(path,script)
        results.append(check(path,script,data))
        if args.save:
            with args.save.open('x') as out:
                json.dump(dict(identity=identity,trace=data),out)
        print(json.dumps(identity,sort_keys=True),flush=True)
    if not args.save:
        assert len(results)==2
        for row in compare(*results):
            print(json.dumps(row,sort_keys=True))
