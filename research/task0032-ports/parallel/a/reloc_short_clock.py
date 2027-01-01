"""One native V2 run with all four branches at N238.
Inputs: same five common paths as reloc_v2_bind.py, pilot directory,
275/500 trace directory, output, then the five --pair values (no switch).
Run with Linux PyPy and assertions. Recheck all raw bytes separately.
"""
from contextlib import ExitStack
import json
from pathlib import Path
import sys
from unittest.mock import patch

import reloc_v2_bind as binding
import reloc_progress as progress

host=binding.host
profile=host.Profile
first=11257959
cases=('0','200','275','500')
write0=profile.write
visit=profile.boundary
finish=host.Pause.record
Grid=progress.model.admit.Grid


def queue(self,earliest):
    if len(self.sent)+15==238:
        for name in ('0','200','500'):
            if self.branch(name):
                self.ms=int(name)
                break
    host.Pause.queue(self,earliest)


def boundary(self,pc):
    t=self.cy
    available=t>=first and not self.skip and self.flag(7)
    action=visit(self,pc)
    if available:
        assert self.mem[0xc1]&0x90==0x90
        choice=self.pc//4 if action else 0
        assert choice in (0,17,21,22,23,25,26)
        self.open_global.observe(t,pc,choice,len(self.reads))
        if choice in (0,25,26):
            self.open_rx.observe(t,pc,choice,len(self.reads))
    return action


def write(self,a,v):
    if a==0x121 and v==4:
        self.open_global=Grid()
        self.open_rx=Grid()
        self.wdi=[]
    if a==0x22 and self.t5 is not None and (v^self.mem[a])&128:
        self.wdi.append((self.cy,self.pc,v>>7))
    return write0(self,a,v)


def record(self,bank):
    raw=finish(self,bank)
    self.t5.advance(self.cy-self.epochs[5])
    extra=dict(epoch=self.epochs[5],phase=self.phase,stop=self.cy,events=self.t5.events[2],
               renewals=self.progress_log,wdi=self.wdi,globalIrq=vars(self.open_global),
               rxIrq=vars(self.open_rx))
    with (self.out/(self.case+'.clock')).open('x') as out:
        print(json.dumps(extra,sort_keys=True,separators=(',',':')),file=out)
    return raw


def run(args):
    common=[Path(p).resolve() for p in args[:5]]
    pilot,home,out=[Path(p).resolve() for p in args[5:8]]
    binding.inputs(home)
    base=binding.binding.baseline(common,pilot)
    images=binding.binding.pair(common,args[8:],base)
    chosen,mapped=binding.machines(images,base,common[3],None)
    assert chosen['native']=='native'
    with ExitStack() as stack:
        for ref,key,fn in ((profile,'boundary',boundary),(profile,'queue',queue),
                           (profile,'write',write),(host.Pause,'record',record),
                           (progress.trial,'write',progress.write),(progress.trial,'read',progress.read),
                           (binding,'PROFILES',cases)):
            stack.enter_context(patch.object(ref,key,fn))
        binding.capture(common,images['native'],mapped['native'][0],out)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=14:raise SystemExit(__doc__)
    run(sys.argv[1:])
