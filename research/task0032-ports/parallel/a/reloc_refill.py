"""Rebind C's prefix experiment to the local Single machine. Pilot only."""
from contextlib import ExitStack
from functools import partial
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile
from tempfile import TemporaryDirectory
import json,sys,struct
import reloc_sites as site
import reloc_ram
import refill as c

assert sha256(Path(c.__file__).read_bytes()).hexdigest()=='dc4e3e23cf4e23277236aa37f340a03bf6dcb7be478a8be98318eb75c996d637'
OLD=c.GUARDS
ORIGIN=124344739
EMPTY=145990040
STARTS=(EMPTY-(c.EMPTY-144000000),EMPTY-24000)
CUT=143800000
route,pair=c.route,c.pair
class Prefix(c.Refill):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.samples=[]
        self.fin=False
    def snap(self,event):
        e,lead=struct.unpack_from('<hH',self.mem,RAM[0xa35])
        read,write=(self.mem[RAM[x]] for x in (0x627,0x626))
        self.samples.append(dict(t=self.cy,event=event,pc=self.pc,n=len(self.commands)+7,
            q=self.mem[RAM[0x168f]],fifo=self.mem[RAM[0x16ec]],
            ring=(write-read)%256,hardware=len(self.fifo),
            tx=(self.mem[RAM[0x66a]]-self.mem[RAM[0x66b]])%64, en=self.mem[0x6e],
            e=e,lead=lead,net=self.nete,xyz=list(self.xyz),loss=self.mem[RAM[0x629]],
            receive=len(self.reads),I=int(self.flag(7))))
    def write(self,a,v):
        super().write(a,v)
        if self.idx==3 and self.cy>=CUT and a in (RAM[0x168f],RAM[0x16ec]):
            self.snap('motion' if a==RAM[0x168f] else 'fifo')
            if a==RAM[0x16ec] and len(self.commands)==54 and v==0:
                self.fin=True
    def retime(self,start):
        super().retime(start)
        self.waiting=True
    def boundary(self,pc):
        if self.fin:
            self.finish()
        if self.cy>=CUT and not self.starts and self.waiting and self.cy>=self.sent[43][1]:
            self.snap('start_boundary')
            self.waiting=False
        before=len(self.guards)
        action=super().boundary(pc)
        if len(self.guards)!=before and self.cy>=CUT:
            self.snap('guard')
        return action
    def finish(self):
        assert self.img.flash.reads>0 and self.cy<147100000 and len(self.commands)==54
        assert self.acked[46][0]==61 and self.sent[43][1]==int(self.profile)
        data=dict(start=int(self.profile),stop=self.cy,pc=self.pc,hold=self.hold,states=self.states,
                  reads=self.reads,commands=self.commands,acks=self.acked,packets=self.sent,
                  retired=self.retired,depths=self.depths,guards=self.guards,storage=self.storage,
                  txevents=self.txevents,temperatures=self.temps,controllers=self.controllers,
                  tx=bytes(self.output).decode('latin1'),book=self.eBook,samples=self.samples,
                  extruder=[v for v in self.e_edges if v[0]>=CUT],rows=self.rows,
                  pilot=True,releaseProof=False)
        (self.out/self.profile).write_text(json.dumps(data,separators=(',',':'))+'\n')
        print('PREFIX',self.profile,self.cy,self.samples[-1],flush=True)
        raise pair.Finished

def locate(img):
    ram=reloc_ram.locations(img)
    rx=img.addr('UsbSerial::rx_')
    assert img.sizes['UsbSerial::rx_']==258
    ram.update({0x626:rx+256,0x627:rx+257})
    assert len(set(ram.values()))==len(ram)
    owner,=[name for name in img.symbols if name.startswith('MotionPlanner::updateLookahead(')]
    entry=img.symbols[owner]
    assert img.sizes[owner]==0x574
    gs=tuple(entry+pc-0x17092 for pc in OLD)
    for pc in (gs[0],gs[2]):
        assert img.code[pc-2][:2]==(2,'cli')
        assert img.code[pc][:3]==(4,'lds',('r24',f'0x{ram[0x168f]:04X}'))
        assert img.code[pc+4][:3]==(2,'cpi',('r24','0x03'))
        assert img.flash[pc:pc+2]==bytes.fromhex('8091')
    return ram,gs

def run(source,previous,native,objdump,control,app,out,aligned):
    global RAM
    for value in (previous,native,control): assert value.is_file()
    site.tools_for(previous,native,objdump)
    assert app.is_dir()
    d=json.loads(aligned.read_bytes())
    ref=json.loads(Path(str(aligned)+'.capture.json').read_text())
    assert sha256(aligned.read_bytes()).hexdigest()==ref['profiles']['aligned']['aligned']
    assert d['hold']==ORIGIN and d['retired'][44][:4]==[EMPTY,0,5134,194]
    img,meta,pins,_=site.load_image(app,objdump)
    assert pins==ref['image']
    RAM,guards=locate(img)
    pcmap=site.sites(img)
    with TemporaryDirectory() as work,ExitStack() as stack,ZipFile(native) as n:
        loader=Path(work)/'loader.hex'
        path='replay-fixture/bootloaders/stk500v2/stk500boot_v2_mega2560.hex'
        loader.write_bytes(n.read(path))
        gates=c.native.verified_gates(loader,objdump,control,native)
        stack.enter_context(reloc_ram.observe(img))
        original=route.base.observers
        def image(target,tools,baseline,ctor):
            assert (target,tools,ctor)==(app,objdump,site.layout(img)['constructor'])
            report=site.preflight(baseline,img,gates,pilot=True)
            assert report==ref['map']
            img.flash=pair.CheckedFlash(img.flash)
            return img
        def observers(ctx,baseline,actual):
            ctx.enter_context(site.observers(pcmap))
            site.startup(ctx,baseline,actual)
        site.replace(stack,c.Refill.write,{a:RAM[a] for a in (0x168f,0x626,0x627,0x16ec)})
        site.replace(stack,c.Refill.boundary,{0x168f:RAM[0x168f]})
        stack.enter_context(patch.multiple(c,GUARDS=guards,CUT=CUT,ORIGIN=ORIGIN,EMPTY=EMPTY))
        stack.enter_context(patch.object(route.base,'image',image))
        stack.enter_context(patch.object(route.base,'observers',observers))
        stack.enter_context(patch.object(pair,'DATE',site.layout(img)['day']))
        stack.enter_context(patch.object(route.start,'synthetic',partial(pair.bank.commissioned,archive=previous)))
        out.mkdir()
        (out/'map.json').write_text(json.dumps(dict(ELF=pins['ELF'],guards=guards,owners={k:RAM[k] for k in (0x168f,0x16ec,0x626,0x627,0x66a,0x66b,0xa35)},starts=STARTS),indent=2))
        print('PILOT',guards,STARTS,flush=True)
        try:
            route.simulate(source,previous,loader,objdump,app,'mesh',out/'unused',pins['PINS'],
                           site.layout(img)['constructor'],partial(Prefix,out=out,starts=STARTS))
        except pair.Finished:
            print('DONE',STARTS,'releaseProof=False',flush=True)
        else: raise AssertionError('missing cut')

if __name__=='__main__':
    if not __debug__: raise RuntimeError('Assertions required')
    run(*(Path(x).resolve() for x in sys.argv[1:]))
