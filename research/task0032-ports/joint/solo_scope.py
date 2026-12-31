"""RF2000-X44 #2995. Observe the last Advance updates, E service and drain in a full run."""
from functools import partial
from hashlib import sha256
from pathlib import Path
import struct
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT.parent/'task0044-lookahead')]
from unittest.mock import patch
from joint import wait_observe as boot
from solo_endpoint_binary import Stream,Print
import solo_block_serial as mixed
import solo_group_long as long_job

PINS={
    'long':'b766c9e625fa6fb82c2eb35138c67111d6bd4879691a9f16a358235a79e9304d',
    'mixed':'bbaa6ac4626bfb18edaa8f16214ae3ddfab9a02b5c29bb83cfe293d55d56424a',
}
UPDATE,RELEASE,DRAIN,CHECK=0x312a8,0x31318,0x2eeb0,0x9fe0
OUTPUT=0xa35


def job(name):
    if name=='mixed':
        packets,spacing=mixed.commands(5880)
    else:
        packets=long_job.packets('wet')
        spacing=[0]*len(packets)
    assert sha256(b''.join(packets)).hexdigest()==PINS[name]
    return packets,spacing


class Observe(Stream):
    def __init__(self,*args,name):
        super().__init__(*args)
        assert self.img.addr('Printer::extrusionOutput')==OUTPUT
        assert self.img.find('StepExecutor::updateAdvanceSteps(')==UPDATE
        assert self.img.find('ExtrusionOutput::drain(')==DRAIN
        self.name=name
        if name=='mixed':
            self.batches[1]=self.batches[1].replace(b'G1 X9.4 F5880',b'G1 X10 Y10 F5880')
        self.packets,self.spacing=job(name)
        self.next_disp[-1]=7+len(self.packets)
        self.updates=[]
        self.published_lead=[]
        self.waits=[]

    def queue(self,earliest):
        if self.sent:
            earliest=max(earliest,self.sent[-1][1]+self.spacing[len(self.sent)])
        super().queue(earliest)

    def boundary(self,pc):
        act=super().boundary(pc)
        if not act and self.sent:
            if pc==UPDATE:
                ptr=self.pair(24)
                self.updates.append((self.cy,self.pair(22),self.get(ptr+58,2),
                                     self.get(ptr+52,2),self.get(ptr+48,4)))
            elif pc==RELEASE:
                self.published_lead.append((self.cy,*struct.unpack_from('<hh',self.mem,OUTPUT),
                                            self.nete,self.get(OUTPUT+5,4)))
            elif pc in (DRAIN,CHECK):
                self.waits.append((self.cy,pc,self.mem[0x168f],self.nete,
                                   *struct.unpack_from('<hh',self.mem,OUTPUT)))
        return act

    def record(self,bank):
        assert len(self.acked)==len(self.sent)==len(self.packets)
        assert len(self.commands)==self.next_disp[-1] and sha256(bank).hexdigest()==boot.BANK
        d=Print.record(self,bank)
        d.update(case=self.name,updates=self.updates,lead=self.published_lead,waits=self.waits,
                 packets=self.sent,acks=self.acked)
        return d


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=9 or sys.argv[1] not in PINS:
        raise SystemExit('Supply long|mixed, new output path and six boot inputs with assertions')
    target,*args=[Path(s).resolve() for s in sys.argv[2:]]
    if target.exists():
        raise ValueError('New trace path required')
    source,previous,loader,objdump,root,archive=args
    boot.validate(root,archive)
    with patch.object(boot.solo_route.start,'synthetic',partial(boot.archived_bank,archive=previous)):
        boot.solo_route.simulate(source,previous,loader,objdump,root,'mesh',target,boot.PINS,
                                 0x3B2EC,partial(Observe,name=sys.argv[1]))
