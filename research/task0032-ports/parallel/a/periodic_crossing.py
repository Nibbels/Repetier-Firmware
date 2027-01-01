"""Offline RF2000-X44 pilot. Run one continuous UART and peripheral trace.

Arguments: early|delayed|rejected FW2992 ZIP2992 NATIVE1436 AVR-OBJDUMP
           ARDUINO3000 PILOT-DIRECTORY new-trace.json
The rejected input intentionally stops on an unresolved Timer0A W1C tie.
"""
from pathlib import Path
import sys
import json
from hashlib import sha256
from functools import partial
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from contextlib import ExitStack
from unittest.mock import patch
import struct

import reloc_sites as site
import reloc_ram
from solo_endpoint_print import Print
from joint.solo_bed import Bed
import solo_mesh_fixture as mesh

route=site.route
pair=site.pair
PILOT='9c95d83b6f60111159ab09180e8d5e2f6fdc7f74720c48c096e717f2be4af375'
DEPTH=(0,)*22+(128,)*99
TICK='(anonymous namespace)::compensationTick'
LAYERS='Printer::layers'
E='Printer::extrusionCompensation'
# Use only the modeled UART for the command stream. The external mesh
# sets the relief to 128. X=1,2,3 on its zero strip prepare the layers.
PREP=[b'G28\n',
      b'M104 S210\nG1 Z0.25 F300\nG1 X1 E0.125 F1200\nG1 Z1.75 F300\nG1 X2 E0.25 F1200\nM400\n',
      b'G1 Z2 F300\nG1 X3 E0.375 F1200\nG92 E0\nG1 X65 Y40 F5880\nG1 Z2.25 F300\nM400\n']
FIRST=b'G1 X85 E1 F150\nG1 Z2.5 E1 F300\n'
FOLLOW=b'G1 X105 E2 F150\n'

class Cut(Exception):
    pass

class Observe:
    def __init__(self,*args):
        super().__init__(*args)
        self.batches=PREP.copy()
        if self.delayed:
            self.batches[1]=self.batches[1].replace(b'S210\n',b'S210\nM140 S60\n')
            self.batches.extend([FIRST,FOLLOW])
        else:
            self.batches.append(FIRST+FOLLOW+b'M400\n')
        self.next_disp=[]
        for i,b in enumerate(self.batches):
            assert len(b)<=127
            self.next_disp.append(sum(data.count(b'\n') for data in self.batches[:i+1]))
        # No auto-stop when the last G1 is admitted. Stop at the sixth
        # actual E booking on that line, while commandLoop is still active.
        if self.delayed: self.next_disp[-1]+=1
        self.tick_addr=self.img.addr(TICK)
        self.ratio=self.img.addr(E)
        self.e=self.img.addr('Printer::extrusionOutput')
        self.layers=self.img.addr(LAYERS)
        self.z=self.img.addr('Printer::zMotion')
        self.count=self.img.addr('PrintLine::queue')+2604
        self.observed=False
        self.samples=[]
        self.edges_job=[]
        self.zcount=0
        self.nx=0
        self.next_e=0
    def state(self):
        return [self.cy,*self.xyz,self.get(self.z+4,4),*struct.unpack_from('<ii',self.mem,self.ratio),self.nete,
                self.mem[self.count],*struct.unpack_from('<6i',self.mem,self.layers)]
    def emit(self,what,show=False):
        row=[what,self.pc, *self.state()]
        self.samples.append(row)
        if show: print('EVENT',what,hex(self.pc),row[2:],flush=True)
    def send(self):
        # Bypass the unrelated pauses in Bed.send. One UART byte takes
        # 640 clocks. Vary only the arrival of complete external batches.
        Print.send(self)
        delay=0
        if self.idx==2 and self.mode_name=='early':
            delay=640
        if self.idx==len(self.batches) and self.delayed:
            delay=48_000_000
        if delay:
            self.host=[(t+delay,b) for t,b in self.host]
            t,line=self.sender[-1]
            self.sender[-1]=(t+delay,line)
            print('SHIFTED HOST',self.sender[-1],flush=True)
        if self.idx==len(PREP)+1:
            self.observed=True
            self.emit('begin',True)
    def write(self,a,v):
        watch=self.observed
        step=watch and a==0x31 and (v&~self.mem[a]&0x49)
        retire=watch and a==self.count and v<self.mem[a]
        super().write(a,v)
        if not watch:return
        if step:
            if step&8:
                self.zcount+=1
                if self.zcount in (1,320): self.emit('z'+str(self.zcount),True)
            if step&1:
                self.nx+=1
                if self.nx in (1,1024,2048,3047,3048):self.emit('x'+str(self.nx),True)
            self.edges_job.append([self.cy,step,*self.xyz])
        if a==self.tick_addr:
            self.emit('tick' if v else 'take')
        if a==self.layers+7 or a==self.layers+23:
            self.emit('layer' if a==self.layers+7 else 'cross',True)
        if a==self.ratio+3:
            self.emit('publish',not self.nx or self.zcount>0 or self.nx==3047)
        if a==self.e and self.pc in (0x36e7e,0x36f22):
            base=self.pc==0x36e7e
            self.emit('base' if base else 'extra',self.nx<=1 or self.zcount>0)
            if self.zcount>0 and base:
                self.next_e+=1
        if retire:self.emit('retire',True)
        if self.next_e>=6:
            raise Cut(self)
    def boundary(self,pc):
        act=super().boundary(pc)
        if self.observed and not act and pc==0x11390:
            self.emit('periodic')
        return act

def run(case,source,previous,native,objdump,control,app,out,*,official=None):
    assert case in ('early','delayed','rejected')
    class Profile(Observe,Bed if case=='delayed' else Print):
        mode_name=case
        delayed=case=='delayed'

    assert __debug__ and not out.exists()
    site.tools_for(previous,native,objdump)
    site.VERIFY(control,site.model.ARDUINO)
    img,meta,pins,own_gates=site.load_image(app,objdump)
    conf=site.layout(img)
    if official is None:
        assert app.is_dir() and pins['ELF']==PILOT
        with ZipFile(control) as z:
            gates=json.loads(z.read('task0032/irq-cpu.json'))['boards'][site.BOARD]['17']['pendingAdvanceGate']
    else:
        # refresh_bind has checked both original archives, tools and bootloader.
        bound,expected,gates=official
        assert app.is_file() and meta==bound and pins==expected
        assert own_gates is None or own_gates==gates
    def image(target,tools,ref,constructor):
        assert (target,tools,constructor)==(app,objdump,conf['constructor'])
        details=site.preflight(ref,img,gates,pilot=official is None)
        print('MAP',details,flush=True)
        img.flash=pair.CheckedFlash(img.flash)
        return img
    with TemporaryDirectory() as work, ZipFile(native) as baseline, ExitStack() as stack:
        loader=Path(work)/'loader.hex'
        path='replay-fixture/bootloaders/stk500v2/stk500boot_v2_mega2560.hex'
        loader.write_bytes(baseline.read(path))
        stack.enter_context(reloc_ram.observe(img))
        stack.enter_context(patch.object(mesh,'DEPTHS',DEPTH))
        site.replace(stack,mesh.expected_ram,{24:128})
        site.replace(stack,route.simulate,{225000000:480000000})
        stack.enter_context(patch.object(route.base,'image',image))
        def startup(holder,ref,candidate):
            if Profile.delayed:
                holder.enter_context(site.observers(site.sites(candidate)))
            return site.startup(holder,ref,candidate)
        stack.enter_context(patch.object(route.base,'observers',startup))
        stack.enter_context(patch.object(pair,'DATE',conf['day']))
        bank=pair.bank.commissioned if Profile.delayed else pair.bank.watch.archived_bank
        stack.enter_context(patch.object(route.start,'synthetic',partial(bank,archive=previous)))
        try:
            route.simulate(source,previous,loader,objdump,app,'mesh',out,
                           pins['PINS'],conf['constructor'],Profile)
        except Cut as cut:
            assert case!='rejected'
            c=cut.args[0]
            print('CUT',c.cy,c.nx,c.zcount,c.next_e,c.nete,flush=True)
            trace=dict(samples=c.samples,edges=c.edges_job,extruder=c.e_edges,
                host=c.sender,commands=c.commands,states=c.states,output=c.output.decode('latin1'),
                elf=pins['ELF'],external=sha256(c.external).hexdigest())
            if Profile.delayed:
                trace.update(x4=len(c.x4),x10=len(c.x10),deadline=c.expiry,
                             controllers=len(c.controllers))
            trace.update(vectors={n:len(r) for n,r in c.rows.items()},releaseProof=False)
            out.write_text(json.dumps(trace))
        else:
            raise AssertionError('missing cut')

if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=9: raise SystemExit(__doc__)
    run(sys.argv[1],*(Path(x).resolve() for x in sys.argv[2:]))
