#!/usr/bin/env python3
"""Compare the actual linked sensor helpers to PR #280, at every 12-bit code.

No analog/peripheral assumptions. Enter lookupCurve via the AVR ABI and
then pass its result to calibratedSensorTemperature on calibrated boards.
The separate linear inputs are exact dyadic values in binary32. Timings
include helper RET but not the outer CALL, ADC access, controller or IRQs.
"""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
from struct import pack, unpack
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import sys

from g1_helper_profile import authenticate_image, file_digest, BOARDS

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/avr-motion-diagnostics'))
import linked_motion

BASE='a3012ab655563d7c92277cc458c73c30e3c80c88'
BASE_ZIP='54da00f7698f0f23506a95504cdf0783e326df00a93cf33a93280785891382ab'


def bits(x):
    return unpack('<I',pack('<f',x))[0]


class Reader:
    def __init__(self,path,board,commit,digest):
        assert file_digest(path)==digest
        with ZipFile(path) as z, TemporaryDirectory() as work:
            assert len(z.namelist())==len(set(z.namelist()))
            meta=json.loads(z.read('summary.json'))
            assert meta['sha']==commit and not meta['failures']
            z.extract(board+'/build/Repetier.ino.elf',work)
            img=linked_motion.Image(path,board)
            self.provenance=authenticate_image(path,board,img,meta,Path(work))
        self.curve=img.find('::lookupCurve(')
        self.calibration=img.find('::calibratedSensorTemperature(') if board!='RF1000' else None
        self.cpu=linked_motion.CPU(img)
        self.digest=sha256()

    def invoke(self,pc):
        cpu=self.cpu
        cpu.sreg=cpu.cy=0
        cpu.calls.clear()
        value=cpu.run(pc)
        assert not cpu.r[1] and cpu.sp==0x21ff and not cpu.return_stack
        assert value>>23 & 255 !=255
        return value,cpu.cy

    def read(self,index,raw):
        cpu=self.cpu
        cpu.r[:]=bytes(32)
        if index<12:
            cpu.r[24]=index
            cpu.setpair(22,raw)
            x,a=self.invoke(self.curve)
        else:
            x,a=bits(raw*(1000 if index==12 else 500)/4096),0
        y,b=self.correct(x)
        self.digest.update(pack('<II',x,y))
        return x,y,a+b

    def correct(self,x):
        if self.calibration is None:
            return x,0
        self.cpu.r[:]=bytes(32)
        self.cpu.r[22:26]=x.to_bytes(4,'little')
        return self.invoke(self.calibration)


def compare(args):
    readers=(Reader(args.base,args.board,BASE,BASE_ZIP),
             Reader(args.candidate,args.board,args.commit,args.digest))
    limits=[]
    for index in range(14):
        low=high=smaller=larger=total=0
        peak=[0,0]
        for raw in range(4096):
            a,b=(r.read(index,raw) for r in readers)
            assert a[:2]==b[:2],(args.board,index,raw,a,b)
            change=b[2]-a[2]
            if not raw:
                low=high=change
            low=min(change,low)
            high=max(change,high)
            smaller+=int(change<0)
            larger+=int(change>0)
            total+=change
            peak=[max(x,y) for x,y in zip(peak,(a[2],b[2]))]
        limits.append(dict(index=index,smaller=smaller,larger=larger,deltaSum=total,
                           minimumDelta=low,maximumDelta=high,peakCycles=peak))
        print(args.board,limits[-1],file=sys.stderr,flush=True)
    knots=0
    if args.board!='RF1000':
        for k in (60,80,100,120,140,160):
            for d in (-1,0,1):
                a,b=(r.correct(bits(k)+d) for r in readers)
                assert a[0]==b[0],(k,d,a,b)
                knots+=1
    assert readers[0].digest.digest()==readers[1].digest.digest()
    return dict(reference=BASE,candidate=args.commit,archiveSha256=args.digest,board=args.board,
                elf=[r.provenance['elfSha256'] for r in readers],
                transcript=readers[0].digest.hexdigest(),pairs=4096*14,knots=knots,
                byInput=limits,releaseProof=False)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    p=ArgumentParser(description=__doc__)
    p.add_argument('base',type=Path)
    p.add_argument('candidate',type=Path)
    p.add_argument('commit')
    p.add_argument('digest')
    p.add_argument('board',choices=BOARDS)
    print(json.dumps(compare(p.parse_args()),indent=2))
