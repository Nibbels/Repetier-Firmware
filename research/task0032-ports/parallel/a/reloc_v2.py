"""X44 Solo pilot. V2 sequence from startup through M400 with two pauses.
Pass source35798809 #2992 #1436 avr-objdump #3000 pilot-dir new-output-dir.
Linux with PyPy and assertions. Both forks vary only future host data.
"""
from contextlib import ExitStack
from functools import partial
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import traceback
from unittest.mock import patch
from zipfile import ZipFile

import reloc_sites as site
import reloc_ram
from solo_endpoint_pause import Pause

route,pair=site.route,site.pair
PILOT='9c95d83b6f60111159ab09180e8d5e2f6fdc7f74720c48c096e717f2be4af375'
BOOT='replay-fixture/bootloaders/stk500v2/stk500boot_v2_mega2560.hex'
GUARDS=(0x170ee,0x170f2,0x175e4,0x175e8,0x175ec,0x17600,0x17604,0x171f4)
CHILD=False


def locations(img):
    global HEAD,TAIL,COUNT,ACTIVE,START,MODE,RECEIVE,GUARD,FIFO
    address=reloc_ram.locations(img)
    HEAD,TAIL,COUNT,ACTIVE,START,FIFO=[address[k] for k in (0x66a,0x66b,0x168f,0x168b,0xc63,0x16ec)]
    MODE=img.addr('(anonymous namespace)::checkedStream')
    key,=[k for k in img.symbols if 'serialReceiveE.' in k]
    RECEIVE=img.addr(key)
    assert (MODE,RECEIVE,img.sizes[key])==(0x4e6,0x20f,18)
    owner,=[k for k in img.symbols if k.startswith('MotionPlanner::updateLookahead(')]
    assert img.sizes[owner]==0x574 and img.addr('PrintLine::queue')+2604==COUNT
    GUARD=tuple(img.symbols[owner]+pc-0x17092 for pc in GUARDS)
    for pc in (GUARD[0],GUARD[2]):
        assert img.code[pc-2][:2]==(2,'cli')
        assert img.code[pc][:3]==(4,'lds',('r24',f'0x{COUNT:04X}'))
        assert img.code[pc+4][:3]==(2,'cpi',('r24','0x03'))


class Profile(Pause):
    def __init__(self,*args,out):
        super().__init__(*args,ms=275)
        self.out=out
        self.case='275'
        self.replies=[]
        self.storage=[]
        self.joins=[]
        self.slots=[]
        self.modes=[]

    def branch(self,name):
        global CHILD
        print('BRANCH',self.cy,name,flush=True)
        pid=os.fork()
        if pid:
            status=os.waitpid(pid,0)[1]
            print('BRANCH RESULT',name,status,flush=True)
            assert status==0,(name,status)
            return False
        CHILD=True
        self.case=name
        sys.stdout=sys.stderr=(self.out/(name+'.log')).open('x')
        return True

    def queue(self,earliest):
        n=len(self.sent)+15
        if n==238 and self.branch('500'):
            self.ms=500
        if n==271 and self.ms==275 and self.branch('ascii'):
            body=b'N271 M400'
            value=0
            for b in body:value^=b
            self.packets[256]=body+b'*'+str(value).encode()+b'\n'
        super().queue(earliest)

    def write(self,a,v):
        if a==HEAD or a==0xc6:
            self.replies.append((self.cy,self.pc,a,v,self.mem[HEAD],self.mem[TAIL],
                                 self.mem[COUNT],self.mem[ACTIVE],self.mem[ACTIVE+1]))
        if a==MODE or a==RECEIVE+17:
            self.modes.append((self.cy,self.pc,a,v,self.mem[MODE],self.get(RECEIVE,4),
                               self.get(RECEIVE+4,4),self.mem[RECEIVE+16],self.mem[RECEIVE+17]))
        if a==FIFO and self.mem[a]!=v:
            self.storage.append((self.cy,self.pc,self.mem[a],v,self.mem[COUNT],
                                 self.get(RECEIVE,4),self.get(RECEIVE+4,4),self.mem[MODE]))
        if self.sent and a==COUNT and self.mem[a]!=v:
            i=self.mem[COUNT-(1 if v>self.mem[a] else 2)]
            j=(i-1)%40
            def slot(k):
                start=START+65*(k%40)
                return self.mem[start:start+65].hex()
            self.slots.append((self.cy,j,slot(j-1),slot(j),slot(j+1),len(self.commands)+7))
        super().write(a,v)

    def boundary(self,pc):
        action=super().boundary(pc)
        if not action and pc in GUARD and self.idx==3:
            self.joins.append((self.cy,len(self.commands)+7,pc,self.mem[COUNT],
                               self.r[24],self.pair(18),self.pair(30),int(self.flag(7))))
        return action

    def record(self,bank):
        data=super().record(bank)
        data.update(replies=self.replies,storage=self.storage,joins=self.joins,
                    slots=self.slots,modes=self.modes,guards=GUARD,case=self.case,
                    elf=PILOT,releaseProof=False)
        raw=json.dumps(data,separators=(',',':')).encode()+b'\n'
        (self.out/(self.case+'.json')).write_bytes(raw)
        print('RECORDED',self.case,sha256(raw).hexdigest(),self.cy,flush=True)
        raise pair.Finished


def run(source,previous,native,objdump,control,app,out):
    site.tools_for(previous,native,objdump)
    site.VERIFY(control,site.model.ARDUINO)
    img,_,pins,_=site.load_image(app,objdump)
    assert app.is_dir() and pins['ELF']==PILOT
    locations(img)
    conf=site.layout(img)
    with ZipFile(control) as z:
        gates=json.loads(z.read('task0032/irq-cpu.json'))['boards'][site.BOARD]['17']['pendingAdvanceGate']
    def image(target,tools,ref,constructor):
        assert (target,tools,constructor)==(app,objdump,conf['constructor'])
        details=site.preflight(ref,img,gates,pilot=True)
        print('MAP',details,GUARD,flush=True)
        img.flash=pair.CheckedFlash(img.flash)
        return img
    with TemporaryDirectory() as work, ZipFile(native) as baseline, ExitStack() as stack:
        loader=Path(work)/'loader.hex'
        loader.write_bytes(baseline.read(BOOT))
        stack.enter_context(reloc_ram.observe(img))
        for fn in (Pause.__init__,Pause.write):
            site.replace(stack,fn,{0x168f:COUNT})
        stack.enter_context(patch.object(route.base,'image',image))
        stack.enter_context(patch.object(route.base,'observers',site.startup))
        stack.enter_context(patch.object(pair,'DATE',conf['day']))
        bank=partial(pair.bank.watch.archived_bank,archive=previous)
        stack.enter_context(patch.object(route.start,'synthetic',bank))
        out.mkdir()
        try:
            route.simulate(source,previous,loader,objdump,app,'mesh',out/'unused',
                           pins['PINS'],conf['constructor'],partial(Profile,out=out))
        except pair.Finished:
            if CHILD:os._exit(0)
            assert all((out/(x+'.json')).is_file() for x in ('275','500','ascii'))
        except BaseException:
            if not CHILD:raise
            traceback.print_exc()
            sys.stderr.flush()
            os._exit(1)
        else:
            raise AssertionError('missing profile')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=8:raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
