"""X44 f37aed6b. Two guarded reads and the four warmups. #3006.zip #1442.zip."""
from hashlib import file_digest
from pathlib import Path
import sys
from types import FunctionType
from unittest.mock import patch

from . import planner_guard as old
from .current_floor import PINS
import solo_route

linked = solo_route.cold_boot.linked
ENTRY, FIRST, SECOND, COUNT = 0x151d6, 0x15232, 0x15728, 0x1697


def minimum(img):
    assert img.find('MotionPlanner::updateLookahead(')==ENTRY
    assert img.code[0x294c6][:3]==(4,'call',('0x151d6',))
    for pc in (FIRST,SECOND):
        assert img.code[pc-2][1]=='cli'
        assert img.code[pc][:3]==(4,'lds',('r24','0x1697'))
        assert img.code[pc+4][:3]==(2,'cpi',('r24','0x03'))
    # Only the fixed PCs in the Python tests change. Branches, weights
    # and call sites come from the current linked program.
    fn = old.program_floor
    move = {(0x17092,0x574):(ENTRY,0x574),0x175fc:0x15740,0x175ec:0x15730,0x175fe:0x15742}
    assert move.keys() <= set(fn.__code__.co_consts)
    code = fn.__code__.replace(co_consts=tuple(move.get(k,k) for k in fn.__code__.co_consts))
    return FunctionType(code,dict(fn.__globals__,READ1=FIRST,READ2=SECOND))(img)


class Stop(Exception):
    pass


class Plan(solo_route.Route):
    """Use Route's actual I-bit and admission rules, with a prepared stack."""
    def __init__(self,img,index):
        linked.CPU.__init__(self,img)
        self.old,self.new = old.prepared(self,index)
        self.b = self.t = self.o = self.tx_empty = 1<<60
        self.tag = self.loop = self.at_loop = self.sph = self.arm = None
        self.irq,self.fifo,self.host = [],[],[]
        self.sticky = self.skip = False
        self.mode,self.ready,self.restores = 'mesh',True,0
        self.rows = {17:[],25:[]}
        self.sites = {}
        self.put(0x6f,2)
        self.put(0x88,65535,2)

    def boundary(self,pc):
        if pc==self.stop:
            raise Stop
        if pc==self.arm:
            self.arm = None
            self.t = self.cy + self.offset + 5*self.resume
            if self.resume:
                # A prepared RX epilogue returning exactly to this instruction.
                self.setflag(7,False)
                self.irq.append((25,len(self.return_stack)))
                self.rows[25].append([])
                self.pushreturn(pc)
                self.pc = 0x339d4
                return True
        if super().boundary(pc):
            assert self.pc==17*4 and len(self.rows[17])==1
            self.selection = pc
            # Only the queue effects of the retiring ISR and its RETI.
            # No assumption about elapsed time of the omitted ISR body.
            worker = linked.CPU(self.img)
            worker.mem[:] = self.mem
            worker.run(self.img.find('MoveQueue::retireFront('))
            assert worker.get(COUNT)==2 and not worker.get(COUNT-4,2)
            self.mem[COUNT-4:COUNT+1] = worker.mem[COUNT-4:COUNT+1]
            self.pc = 0x2bf1a
            return True
        if pc in (FIRST,FIRST+4,SECOND,SECOND+4,0x15338,0x15730,0x15744,0x15748):
            assert pc not in self.sites and not self.flag(7)
            self.sites[pc] = self.cy,self.get(COUNT)
            if pc in (FIRST+4,SECOND+4):
                assert self.sites[pc-4]==(self.cy-2,self.r[24])
        return False

    def segment(self,start,stop):
        self.stop = stop
        try:
            self.run(start)
        except Stop:
            pass
        assert self.pc==stop and self.flag(7) and not self.return_stack

    def plan(self):
        self.pushreturn(0x3fffe)
        self.segment(ENTRY,0x3fffe)
        pair = 0x15730 in self.sites
        assert bool(self.get(self.new+54,2))==pair
        assert self.get(self.new)==13
        return pair


def probe(img,arm,offset=0,resume=False,mode='mesh'):
    c = Plan(img,0)
    c.arm,c.offset,c.resume,c.mode = arm,offset,resume,mode
    pair = c.plan()
    assert c.get(c.old+56,2)==c.get(c.new+54,2)==6009*pair
    assert c.get(COUNT)==2 and not c.irq
    t,depth = c.sites[FIRST]
    if SECOND not in c.sites:
        assert depth==2 and c.sites[0x15338]==(t+6,2) and t==c.rows[17][0][2]+1
        return 'first',c.selection
    u,depth = c.sites[SECOND]
    if not pair:
        assert depth==2 and c.sites[0x15744]==(u+5,2) and c.sites[0x15748]==(u+9,2)
        if c.selection==SECOND-2:
            assert u==c.rows[17][0][2]+1
        return 'second',c.selection
    assert depth==3 and c.sites[0x15730]==(u+4,3)
    return 'pair',c.selection,c.rows[17][0][1]-u


def warmup(img):
    for index in (0,36,37,39):
        for relax in (0,1,70):
            n = 0 if relax else 4
            c = Plan(img,(index+n)%40)
            c.put(COUNT-4,0,2)
            c.put(COUNT-2,index)
            c.put(COUNT-1,index)
            c.put(COUNT,0)
            c.put(0xa41,relax)
            c.setpair(28,0x2100)
            c.put(0x2100+94,1)  # pathOptimize
            c.segment(0x28a46,0x28a7c)
            assert c.r[16]==(index+n)%40 and c.get(0x2100+87)==bool(n)
            c.segment(0x2927e,0x292c0)
            assert c.get(COUNT)==n and c.get(COUNT-1)==(index+n)%40
            if n:
                assert c.get(c.old,2)==0x107
            assert not c.plan() and SECOND not in c.sites
            assert c.sites[0x15338][0]-c.sites[FIRST][0]==(6 if relax else 54+3*(index==36))


def check(path,pin):
    with path.open('rb') as f:
        assert file_digest(f,'sha256').hexdigest()==pin
    img = linked.Image(path,'RF2000-X44')
    assert all(img.code[pc][1]=='reti' for pc in (0x339d4,0x2bf1a))
    floor = minimum(img)
    assert img.addr('Printer::extrusionOutput')+4==0xa41
    with patch.object(old,'COUNT',COUNT):
        assert probe(img,FIRST-2)==('first',FIRST-2)
        assert probe(img,FIRST-2,resume=True)==('second',0x1528a)
        assert probe(img,SECOND-2)==('second',SECOND-2)
        assert probe(img,SECOND-4,resume=True)==('second',SECOND-2)
        assert probe(img,SECOND-2,resume=True)==('pair',0x15742,19)
        assert probe(img,SECOND-2,1)==('pair',0x15742,19)
        assert probe(img,SECOND-2,1,mode='delayed')==('pair',0x152e6,21)
        print(path.name,floor,flush=True)
        warmup(img)
    return floor


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit(__doc__)
    a,b = (check(Path(path),pin) for path,pin in zip(sys.argv[1:],PINS,strict=True))
    assert a==b
    print('Guard PASS releaseProof=False')
