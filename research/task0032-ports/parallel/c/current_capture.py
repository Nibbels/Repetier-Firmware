"""X44 f37aed6b, forked V1 probes for C and D. See current.md for inputs."""
from contextlib import ExitStack
from functools import partial
from hashlib import sha256
import json
import os
from pathlib import Path
import struct
import sys
import traceback
from unittest.mock import patch
from zipfile import ZipFile

import reloc_refill as p

c,site=p.c,p.site
FIRMWARE='f37aed6bc53913fe7100cc0869e352e302e53b6a'
A='fd2a440b35046fb747cb38e318a848c4638519a1'
ARDUINO='5c63b1ab2d6d10b99a39122e63323c592317d1f545710575fd069aeb44bb58bb'
NATIVE='ac7baf6c9d77d18abad124a93729c54c1a6356860be0fe0f2673af9587809c73'
ELFS={ARDUINO:'b324bad2661b31782bf024d73192efb81e17c0f8624a6db87d28c78119c7ffcb',
      NATIVE:'5c704fa8b53112f81477370478699d13b00dca715f2a490010f562a0a8ae2297'}
CUT=p.CUT
EARLY,LATE=p.STARTS
ALIGNED=p.ORIGIN+156068019-124379000-31000
FIRST=(0,42000,46000,50000,55000,60000)
REG=(-62000,-54000,-48000,0)
IDLE=(0,6000,8800,10400,12800)
assert (CUT,EARLY,LATE,ALIGNED)==(143800000,143964319,145966040,156002758)


def load(objdump,control,app):
    assert control.is_file() and app.is_file()
    site.VERIFY(control,ARDUINO)
    img,meta,pins,_=site.load_image(app,objdump)
    assert meta['BUILD']==FIRMWARE and pins['ELF']==ELFS[meta['ARCHIVE']]
    with ZipFile(control) as z:
        info=json.loads(z.read('summary.json'))
        irq=json.loads(z.read('task0032/irq-cpu.json'))
        assert info['sha']==irq['testedMerge']==FIRMWARE and not info['failures']
        v=irq['boards'][site.BOARD]['17']
        assert v['conditionalOwnCpuBudget']['elfSha256']==ELFS[ARDUINO]
        assert sha256(z.read(site.BOARD+'/build/Repetier.ino.elf')).hexdigest()==ELFS[ARDUINO]
    return img,meta,pins,v['pendingAdvanceGate'],p.locate(img)


class Probe(c.Refill):
    def __init__(self,*args,out):
        super().__init__(*args,out=out,starts=())
        self.marks=[]
        self.schedule=[(CUT,(LATE,)+tuple(EARLY+x for x in FIRST))]
        self.start=0
        self.done=False
        self.next_cut=CUT

    def snapshot_port(self,t,event,pc):
        mem=self.mem
        def content(head,n):
            a,b=mem[head],mem[head+1]
            return bytes(mem[head-n+((b+i)%n)] for i in range((a-b)%n)).hex()
        self.marks.append(dict(t=t,event=event,pc=pc,rx=content(RAM[0x626],256),
            tx=content(RAM[0x66a],64),fifo=list(self.fifo),lines=mem[RAM[0x16ec]],
            motion=mem[RAM[0x168f]],xyz=list(self.xyz),n=len(self.commands)+7,
            loss=mem[RAM[0x629]],net=self.nete,port=mem[0x22],
            e=bytes(mem[RAM[0xa35]:RAM[0xa35]+17]).hex(),
            z=struct.unpack_from('<5i',mem,RAM[0x45e]),
            timsk0=mem[0x6e],ocr0a=mem[0x47],ocr0b=mem[0x48],
            nextA=self.next_a,b=self.b,o=self.o,timer=self.t,udrEnd=self.tx_end,
            ctrl=mem[0xc1],adc=len(self.published),irq=[r[0] for r in self.irq]))

    def write(self,a,v):
        super().write(a,v)
        if self.cy>=CUT and self.idx==3:
            if a==RAM[0x168f]:
                self.snapshot_port(self.cy,'motion',self.pc)
                # First X-only move after N57 ends at this distinct coordinate.
                if self.profile!='pause' and self.retired and self.retired[-1][0]==self.cy:
                    if self.xyz==[5213,194,717]:
                        self.done=True
            elif a==RAM[0x16ec]:
                self.snapshot_port(self.cy,'command',self.pc)

    def partition(self):
        cut,starts=self.schedule.pop(0)
        assert self.profile=='pause' and self.hold==p.ORIGIN and cut<=self.cy<cut+10
        assert len(self.acked)==43 and len(self.sent)==48 and not self.fifo
        assert self.sent[43][1]==p.ORIGIN+32000000
        assert list(self.host)==[(s+640*i,v) for (_,s,_),frame in
                zip(self.sent[43:],self.packets[43:48],strict=True) for i,v in enumerate(frame,1)]
        print('CUT',self.cy,starts,flush=True)
        for start in starts:
            pid=os.fork()
            if pid==0:
                try:
                    sys.stdout=sys.stderr=(self.out/(str(start)+'.log')).open('x')
                    self.profile=str(start)
                    self.start=start
                    self.next_cut=1<<60
                    self.retime(start)
                    return
                except BaseException:
                    traceback.print_exc()
                    os._exit(1)
            assert os.waitpid(pid,0)[1]==0 and (self.out/str(start)).is_file(),start
            print('END',start,flush=True)
        if cut==CUT:
            # Use a measured regulator entry only to select additional *inputs*.
            # No state is ever copied back from any child into the CPU.
            d=json.loads((self.out/str(LATE)).read_text())
            r,=[t for t,q in d['controllers'] if 144300000<t<LATE]
            self.schedule=[(r-65000,tuple(r+x for x in REG)),
                           (ALIGNED-10000,tuple(ALIGNED+x for x in IDLE))]
        if not self.schedule:
            raise c.pair.Finished
        self.next_cut=self.schedule[0][0]
        assert self.cy<self.next_cut

    def boundary(self,pc):
        if self.cy< CUT:
            return super().boundary(pc)
        if self.cy>=self.next_cut:
            self.partition()
        if self.start and self.cy>=self.start+340000 and (self.done or self.cy>self.start+3400000):
            self.finish()
        t=self.cy
        prev=len(self.guards)
        act=super().boundary(pc)
        if act and self.pc==26*4:
            self.snapshot_port(t,'tx',pc)
        elif not act and pc in WATCH:
            self.snapshot_port(t,WATCH[pc],pc)
        elif len(self.guards)!=prev:
            self.snapshot_port(t,'guard',pc)
        return act

    def finish(self):
        assert self.img.flash.reads>0 and self.acked[46][0]==61
        assert self.start==self.sent[43][1] and self.profile==str(self.start)
        data=dict(start=self.start,stop=self.cy,pc=self.pc,hold=self.hold,done=self.done,
                  states=self.states,reads=self.reads,commands=self.commands,
                  acks=self.acked,packets=self.sent,retired=self.retired,depths=self.depths,
                  guards=self.guards,storage=self.storage,txevents=self.txevents,
                  temperatures=self.temps,controllers=self.controllers,offers=self.offers,
                  txSelections=self.txs,grants=self.grants,bedGrants=self.bedgrants,
                  tx=bytes(self.output).decode('latin1'),book=self.eBook,samples=self.marks,
                  extruder=self.e_edges,pulses=[r for r in self.pulses if r[0]>=CUT],
                  rows=self.rows,published=self.published,releaseProof=False)
        (self.out/self.profile).write_text(json.dumps(data,separators=(',',':'))+'\n')
        raise c.pair.Finished


def run(source,previous,original,objdump,control,app,out):
    global RAM,WATCH
    site.tools_for(previous,original,objdump)
    img,meta,pins,gates,placed=load(objdump,control,app)
    RAM,guards=placed
    guard_map=dict(zip(guards,p.OLD,strict=True))
    pcmap=site.sites(img)
    WATCH={pcmap[0x2b740]:'regulator',pcmap[0xe438]:'heater'}
    out.mkdir()
    with ExitStack() as stack,ZipFile(original) as z:
        path='replay-fixture/bootloaders/stk500v2/stk500boot_v2_mega2560.hex'
        loader=out/'loader.hex'
        loader.write_bytes(z.read(path))
        if app!=control:
            with ZipFile(app) as alt:
                assert alt.read(path)==loader.read_bytes()
        stack.enter_context(p.reloc_ram.observe(img))
        def image(target,tools,ref,ctor):
            assert (target,tools,ctor)==(app,objdump,site.layout(img)['constructor'])
            report=site.preflight(ref,img,gates)
            assert not report['pilotOnly']
            (out/'map.json').write_text(json.dumps(dict(program=meta,pins=pins,report=report,
                   guards=guard_map,watch=WATCH),sort_keys=True,indent=2)+'\n')
            img.flash=c.pair.CheckedFlash(img.flash)
            return img
        def observers(ctx,baseline,actual):
            ctx.enter_context(site.observers(pcmap))
            site.startup(ctx,baseline,actual)
        site.replace(stack,c.Refill.write,{a:RAM[a] for a in (0x168f,0x626,0x627,0x16ec)})
        site.replace(stack,c.Refill.boundary,{0x168f:RAM[0x168f]})
        stack.enter_context(patch.multiple(c,GUARDS=tuple(guard_map),EMPTY=p.ORIGIN+32000000))
        stack.enter_context(patch.multiple(c.route.base,image=image,observers=observers))
        stack.enter_context(patch.object(c.pair,'DATE',site.layout(img)['day']))
        stack.enter_context(patch.object(c.route.start,'synthetic',partial(c.pair.bank.commissioned,archive=previous)))
        try:
            c.route.simulate(source,previous,loader,objdump,app,'mesh',out/'unused',pins['PINS'],
                             site.layout(img)['constructor'],partial(Probe,out=out))
        except c.pair.Finished:
            print('DONE',meta['ARCHIVE'],len(list(out.glob('[0-9]*[0-9]'))),flush=True)
        else:
            raise AssertionError('missing cut')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=8:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
