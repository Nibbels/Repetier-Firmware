"""X44. One continuous CPU slice from inside the hotend controller past two Z interrupts."""
from argparse import ArgumentParser
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint.wait_credit import g,Hotend,ack,packet,pair

E,tx = packet.signed.E,g.tx
Raw = g.base.cold_boot.linked.CPU
ZERO = 4096
START = -3090
DATA = packet.QUEUED[-5:]+packet.pkt.PACKET[:5]
OFFSETS = range(1,11)


def frames(x):
    if type(x) is not int or x not in OFFSETS:
        raise ValueError('Expected an early N21 offset')
    return [(t-608,t,b) for i,b in enumerate(DATA)
            for t in (ZERO-486+x+(i-4)*640,)]


def eligible(op,args,defer):
    if op in ('sei','reti'):
        return False
    return not (defer and op=='out' and int(args[0],0)==0x3f)


def predicted(x,defer,event_first,turn):
    if type(x) is not int or x not in OFFSETS:
        raise ValueError('Unexpected offset')
    read = (835 if x<=8 else 1142) if turn else 2111+2*defer
    fifth = frames(x)[9][0]-ZERO
    return read,read>fifth or (read==fifth and event_first)


class Start(Exception):
    pass


class Slice(Hotend):
    active = False

    def prepare_slice(self,target,device,rx,x,event_first,turn,defer,cost):
        # Obtain the actual foreground PC, registers, stack and reserved sample.
        # The earlier, uninterrupted controller run is only an initializer.
        self.targettime = target-706
        try:
            self.profile('first')
        except Start:
            pass
        else:
            raise AssertionError('Missing controller boundary')
        assert self.pc==0x3ba38 and self.flag(7) and self.get(0x88c)==31
        self.cy = ZERO+START
        self.active,self.defer,self.cost = True,defer,cost
        self.trace,self.irq,self.services,self.sends,self.edges = [],[],[],[],[]
        self.timer = device(8,64,0,213-ZERO//64,(184,192))
        self.match = 40-3001
        self.rx = rx(frames(x),peripheral_first=event_first)
        # CR of ACK16 enters the shifter right here. LF and all of ACK17
        # are published. The earlier packet and output history is assumed.
        self.ready = self.cy
        for a,v in ((tx.B,0xb8),(0xc2,6),(0xc4,3),(tx.HEAD,1),(tx.TAIL,57),
                    (tx.UDR,13),(0x627,134),(0x626,195)):
            self.put(a,v)
        self.put(0x524,129,2)
        for i,b in enumerate(b'\nok 17\r\n'):
            self.put(tx.RING+((57+i)&63),b)
        self.mem[0x526+134:0x526+195] = packet.QUEUED[:-5]
        # Released keys, output PL1 already negative or requiring reversal.
        for a in (0x23,0x100,0x103,0x109,0x32):
            self.put(a,255)
        for a,v in ((0x21,0x54),(0x22,4),(0x107,1),(0x108,1),(0x30,8),
                    (0x10a,2),(0x10b,2*turn),(0x6e,7),(0x47,184),(0x48,192),
                    (0x6f,2),(0x672,12),(0x673,12),(0x78b,1),(E+4,70),
                    (E+13,-1),(E+15,1),(0x487,1),(0x488,1),(0x20d,15),
                    (0x168e,1),(0x168f,1),(0x4fb,12),(0x4f7,6),
                    (0x7a,0x97),(0x78,107),(0x79,0),(0x4cd,6)):
            self.put(a,v)
        for a,v in ((E,-2),(0x88,3000),(0x484,320),(0x482,1664)):
            self.put(a,v,2)
        for a,v in ((E+5,36),(0x45e,1000),(0x462,1000),(0x47e,256000),
                    (0x46a,-400),(0x46e,0),(0x208,45015)):
            self.put(a,v,4)

    def read(self,a):
        if not self.active:
            return super().read(a)
        if a==0x84:
            self.put(a,(self.cy-ZERO-40)%3001,2)
        if a in (0x94,0x124):
            self.put(a,2000+(self.cy-ZERO)//256,2)
        if a in (0x35,0x46,0x47,0x48):
            self.timer.advance(self.cy)
            self.put(0x35,self.timer.flags)
            self.put(0x46,self.timer.counter)
            assert self.timer.ocr==[self.get(0x47),self.get(0x48)]
        if a==tx.A:
            self.rx.assert_stable_status_head(self.cy,self.cy+1)
            return self.rx.status(self.cy,tx_status=tx.READY*int(self.cy>=self.ready))
        if a==tx.UDR:
            return self.rx.begin_read(self.cy,self.cy+1)
        return Raw.read(self,a)

    def write(self,a,v):
        if not self.active:
            return super().write(a,v)
        assert a not in (0x44,0x45,0x46,0x84,0x85,0x524,0x525,tx.HEAD)
        if a==0x35:
            self.timer.clear(v,self.cy,'W1C')
            v = self.timer.flags
        if a in (0x47,0x48):
            self.timer.write_ocr(a-0x47,v,self.cy)
        if a in (0x36,0x38):
            v = self.get(a)&~v
        if a==tx.UDR:
            assert self.cy>=self.ready and self.cy-ZERO==self.irq[-1][1]+42
            self.ready = max(self.cy,self.ready+640)
            self.sends.append((self.cy-ZERO,self.ready-ZERO,v))
        Raw.write(self,a,v)

    def choose(self):
        if self.get(0x36)&self.get(0x6f)&2:
            self.put(0x36,0)
            return 17
        flags = self.timer.flags & self.get(0x6e)
        assert not flags&1
        for bit,n in ((2,21),(4,22)):
            if flags&bit:
                self.timer.clear(bit,self.cy,'vector')
                return n
        if self.rx.pending and self.get(tx.B)&128:
            return 25
        if self.cy>=self.ready and self.get(tx.B)&tx.READY:
            return 26
        return None

    def boundary(self,pc):
        if not self.active:
            if self.cy==self.targettime and pc==0x3ba38:
                raise Start
            return super().boundary(pc)
        now = self.cy-ZERO
        assert now<2690
        self.timer.advance(self.cy)
        self.rx.advance(self.cy)
        if now>=self.match:
            assert self.get(0x88,2)==3000 and not self.get(0x36)&2
            self.put(0x36,2)
            self.match += 3001
        op,args = '',()
        if self.trace:
            p,t = self.trace[-1]
            _,op,args,_ = self.img.code[p]
            if pc in (4*17,4*21,4*22,4*25,4*26):
                assert self.irq[-1][:2]==(pc//4,now-5)
                op = ''
            else:
                assert now-t==self.cost(p,pc),(p,pc,now-t)
        if op=='reti':
            n,t,resume,saved = self.irq.pop()
            assert resume==pc and saved==self.context()
            self.services.append((n,t,now-t,pc))
            if now>1800 and not self.rx.pending and n==25:
                raise g.base.cold_boot.Done
        if self.flag(7) and eligible(op,args,self.defer):
            n = self.choose()
            if n:
                self.irq.append((n,now,pc,self.context()))
                self.setflag(7,False)
                self.pushreturn(pc)
                self.cy += 5
                self.pc = 4*n
                return True
        self.trace.append((pc,now))

    def replay(self):
        try:
            self.run(self.pc,6000)
        except g.base.cold_boot.Done:
            pass
        else:
            raise AssertionError('Missing receive return')
        assert not self.irq and self.match==3041

    def verify(self,x,event_first,turn):
        services = sorted(self.services,key=lambda r:r[1])
        assert [(t,d,pc) for n,t,d,pc in services if n==17]==[
            (-2932,1040,0x3ba3c),(40,1764 if turn else 1439,g.CLI)]
        assert [(t,d) for n,t,d,pc in services if n==22]==[(-1279,333)]
        pulses = [t for n,t,d,pc in services if n==21 and d==231]
        second = (885 if x<=8 else 877) if turn else 1845+2*self.defer
        assert pulses==[-1733,second]
        assert all(d=={25:82,26:74}[n] for n,t,d,pc in services if n in (25,26))
        assert (g.BEGIN,0) in self.trace and (g.CLI,40+(1764 if turn else 1439)) in self.trace
        assert (26,794,74,0xec26) in services if not turn else (0x311d6,676) in self.trace
        assert self.timer.events=={1:[],2:[ZERO-1792,ZERO+832],4:[ZERO-1280]}
        assert self.get(0x88,2)==3000 and self.get(0x6f)==2 and self.get(0x6e)==7
        assert self.get(0x4cd)==7 and self.get(0x4fb)==14 and self.get(0x4f7)==7
        assert self.get(0x7ec)==250 and self.get(0x7ed)==0 and self.get(0x71)==2
        assert self.get(0x98,2)==(14508 if turn else 14506) and self.get(0x4fe)==1
        assert self.get(0x45e,4)==999 and self.get(0x462,4)==1000 and self.get(E,2)==0
        assert self.get(E+13,1,True)==-1 and not self.get(0x10b)&2
        z = 679+12*turn
        assert [(a,v,t-ZERO) for a,v,t in self.edges]==[
            ('E0',1,-1618),('E0',0,-1587),('Z',1,z),('Z',0,z+84),
            ('E0',1,second+115),('E0',0,second+146)]
        assert bytes(v for t,u,v in self.sends)==b'\nok 17\r'
        assert [u for t,u,v in self.sends]==[-2450,-1766,-1126,-486,154,794,1434]
        assert self.get(tx.TAIL)==0 and self.get(tx.HEAD)==1 and self.get(tx.RING)==10
        assert self.get(tx.FLAGS)==0 and self.get(0x524,2)==129
        read,lost = predicted(x,self.defer,event_first,turn)
        assert self.rx.reads[5]['readComplete']==ZERO+238
        assert self.rx.reads[6]['readComplete']==ZERO+read
        assert self.rx.dropped==([(frames(x)[9][0],8)] if lost else [])
        assert self.rx.dor==lost and not self.rx.shift and not self.rx.pending_read
        assert self.rx.frames[-1]['complete']>self.cy and not self.rx.pending
        assert [v['id'] for v in self.rx.reads]==list(range(9-int(lost)))
        assert all(v['status']==0 for v in self.rx.reads)
        expected = packet.QUEUED+packet.pkt.PACKET[:4-int(lost)]
        assert self.get(0x627)==134 and self.get(0x626)==134+len(expected)
        assert self.mem[0x526+134:0x526+134+len(expected)]==expected
        return lost


def evaluate(root,inputs):
    _,img,ins,irq,edge = inputs
    path = root/'tools/task0032/avr_peripherals.py'
    g.base.verify(path,g.wait_window.c.TIMER)
    device = runpy.run_path(str(path))['NormalTimer']
    rx = g.receiver(root)
    @lru_cache(None)
    def cost(p,q):
        return edge(ins,irq['cost'],irq['target'],(p,),(q,))
    h = Hotend(img)
    tr = h.profile('first')
    target = h.starts[0]-40
    assert target==5757 and target-706 in set(ack.eligible(img,tr))
    assert h.callsizes==[(0,250)]
    rows,digest = [],sha256()
    for turn in (False,True):
        for defer in (False,True):
            for event_first in (False,True):
                lost = []
                for x in OFFSETS:
                    c = Slice(img)
                    c.prepare_slice(target,device,rx,x,event_first,turn,defer,cost)
                    c.replay()
                    if c.verify(x,event_first,turn):
                        lost.append(x)
                    data = [x,turn,defer,event_first,c.trace,c.services,c.sends,c.edges,
                            c.rx.reads,c.rx.dropped,c.minsp]
                    digest.update(json.dumps(data,sort_keys=True,separators=(',',':')).encode())
                    digest.update(bytes(c.r)+bytes(c.mem))
                assert lost==([] if turn else list(range(1,5+2*defer+event_first)))
                rows.append(dict(turn=turn,defer=defer,eventFirst=event_first,dropped=lost))
    return dict(cases=len(rows)*len(OFFSETS),rows=rows,trace=digest.hexdigest())


def check(root,*paths,jobs=4):
    rows = pair.collect(root,*paths,jobs=jobs,evaluate=evaluate)
    assert len(rows)==len(pair.ORDER) and all(row==rows[0] for row in rows)
    first,pcs = rows[0]
    assert {0x3ba38,0xe438,0xec26,0x29f80,0xde98,0xda80,0x311d6,0x311e8}<=set(pcs)
    return dict(builds=list(pair.ORDER),distinctFetchedAddresses=len(pcs),perImage=first,
                conditional=True,prepared=True,firstGapOnly=True,runHistory=False,
                physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('source')
    parser.add_argument('images',nargs=4,metavar='ZIP')
    parser.add_argument('--jobs',type=int,default=4)
    args = parser.parse_args()
    print(json.dumps(check(args.source,*args.images,jobs=args.jobs),sort_keys=True))
