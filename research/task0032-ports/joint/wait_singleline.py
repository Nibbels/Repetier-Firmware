"""X44. Two planned one-step lines and a live, nested forward DIR in the last one."""
from functools import lru_cache
from itertools import product
from pathlib import Path
import json
import runpy
import struct
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_activation as activation, wait_prior as prior, wait_release as release

hand,interval,pair = activation.hand,activation.interval,activation.pair
QUEUE,ACTIVE,COUNT = activation.QUEUE,activation.ACTIVE,activation.COUNT
LINE = QUEUE+65
TOTAL = 761906
MODES = ('off','fraction','carry')
MATCH = {15:-5962,16:-2961}


def own(mode,left,delta):
    if mode not in MODES or left not in (0,1) or delta not in range(256):
        raise ValueError('Expected ratio mode, final queue length and unsigned OCR distance')
    return (1614,1651,1695)[MODES.index(mode)] - 78*left + 18*(delta>1)


def first_period(maximum,acceleration):
    if not 1<=maximum<=31250 or not 1<=acceleration<1024000000:
        raise ValueError('Invalid rate or acceleration')
    denom = min(maximum,activation.isqrt(acceleration))
    return (32000000-1)//denom+2  # ceil plus the inclusive compare tick


def planned(img):
    """The actual low-depth X+ E+ planner call, given one step on each axis."""
    c = hand.cold_boot.linked.CPU(img)
    c.sreg = 128
    def raw(x):
        return struct.unpack('<I',struct.pack('<f',x))[0]
    x = struct.unpack('<f',struct.pack('<f',152.38))[0]
    draft,dist,request = 0x1d00,0x1c00,0x1e00
    c.put(COUNT,1)
    c.put(LINE+3,0x9f)
    for i,steps in enumerate((1,0,0,1)):
        c.put(LINE+4+4*i,steps,4)
        c.put(dist+4*i,raw(steps/(x,x,1280,280)[i]),4)
        c.symput('Printer::maxFeedrate_',raw((150,150,9,25)[i]),4,4*i)
        c.symput('Printer::maxPrintAccelerationStepsPerSquareSecond_',
                 (228570,228570,128000,1680000)[i],4,4*i)
    c.setpair(24,LINE)
    c.setpair(22,dist)
    c.r[20] = 0
    c.run(img.find('PrintLine::setSegmentGeometry('))
    assert c.get(LINE+2)==3 and c.get(LINE+60,4)==1
    for name,value in (('Printer::maxXYJerk_',10),('Printer::maxZJerk_',1),('Extruder::motionJerk_',12)):
        c.symput(name,raw(value),4)
    c.symput('Extruder::current',img.addr('extruder'),2)
    c.symput('extruder',raw(20),4,25)
    c.symput('(anonymous namespace)::supply',5405,2,4)
    c.symput('(anonymous namespace)::supply',5,1,9)
    c.put(request,raw(1),4)
    c.r[18:22] = struct.pack('<f',98)
    c.r[16],c.r[14] = 1,1
    for r,v in ((24,LINE),(22,dist),(12,0),(10,request),(8,draft)):
        c.setpair(r,v)
    c.run(img.find('MotionPlanner::prepareCheckedMove('))
    assert c.r[24]==1 and not c.edges and c.flag(7) and not c.return_stack
    assert struct.unpack_from('<IHHHHI',c.mem,LINE+48)==(228570,42,0,0,1310,1)
    assert first_period(42,228570)==TOTAL
    return bytes(c.mem[LINE:LINE+65])


def publish(c,slot,index):
    # With one active old slot, neither repeat compression nor a grid
    # extension is eligible. Endpoints are chosen by the actual planner.
    ptr = QUEUE+65*index
    assert c.get(COUNT)==1 and c.get(COUNT-1)==index and c.get(ACTIVE,2)==ptr-65
    c.mem[ptr:ptr+65] = slot
    c.setpair(24,QUEUE)
    c.execute(c.img.find('MotionPlanner::updateLookahead('))
    assert c.get(ptr)==13 and c.get(ptr+54,4)==0
    c.put(ptr,c.get(ptr)|128)
    c.r[24] = 1
    c.execute(c.img.find('MoveQueue::publish('))
    assert c.r[24]==1 and c.get(COUNT)==2 and c.get(COUNT-1)==index+1
    c.execute(c.img.find('MoveQueue::extendLookahead('))
    assert c.get(ptr+54,4)==0


def arm(c,ptr,balance):
    # Activation plus service-only compares with a settled Z request.
    assert c.get(COUNT)==1 and not c.get(ACTIVE,2)
    total = 0
    for i in range(23):
        c.vector(17)
        pcs = [pc for pc,*_ in c.trace]
        assert (activation.MOVE in pcs)==(i==0)
        if not i:
            assert [pc for pc in pcs if pc in (0x30c8a,0x2ceb2,0x312a8,0x3154e,0x2cc84)]==[
                0x30c8a,0x2ceb2,0x312a8,0x3154e,0x2cc84]
        assert c.get(ACTIVE,2)==ptr and c.get(ptr+60,4)==1
        assert c.get(activation.RATE,2)==0 and c.state()==(balance,0,70,0,-1,0,5)
        period = c.get(0x88,2)+1
        total += period
        assert (period,c.symget('stepperWait',4))==(32769 if i<22 else 40988,TOTAL-total)
    assert total==TOTAL


def before(img,slot,mode,left):
    """Generate +1 against DIR− from q=0. Only nominal motion state crosses to the timing test."""
    c = hand.Cpu(img,q=0,direction=-1)
    ratio = interval.AUTO if mode!='off' else 0
    rem = 18*ratio if mode=='carry' else 0
    for a,v,w in ((0x6b1,38000,4),(0xa46,1000,4),(0xa4e,1000,4),(ACTIVE,QUEUE,2),
                  (QUEUE+3,0x99,1),(COUNT-1,1,1),(COUNT,1,1),(0x78b,1,1),(0x88,1000,2),
                  (0x672,13,1),(0x673,13,1),(0x100,2,1),(0x488,1,1),(0x484,320,2),
                  (0x462,1000,4),(0x20d,15,1),(0x208,0,4),(hand.E+4,70,1),
                  (interval.ss.RATIO,ratio,4),(interval.ss.REM,rem,4)):
        c.put(a,v,w)
    c.symput('Extruder::current',img.addr('extruder'),2)
    publish(c,slot,1)
    c.setpair(24,QUEUE)
    c.setpair(22,0)
    c.execute(img.find('StepExecutor::finishQueuedSegment('))
    assert int.from_bytes(c.r[22:26],'little')==1000
    arm(c,LINE,0)
    publish(c,slot,2)
    c.vector(17)
    assert [(a,b) for a,b,_ in c.edges]==[('X',1),('X',0)]
    assert c.get(LINE+60,4)==0 and c.state()==(1,0,70,0,-1,0,5)
    assert c.get(interval.ss.REM,4)==rem+ratio
    arm(c,LINE+65,1)
    if left:
        publish(c,slot,3)
    assert c.get(interval.ss.REM,4)==rem+ratio and c.state()==(1,0,70,0,-1,0,5)
    return bytes(c.mem)


class Productive(hand.Cpu):
    """One fresh Timer1. Timer0 runs continuously. Other IRQs are excluded here."""
    def read(self,a):
        if a==0x84:
            self.put(a,self.cy,2)
            if self.pc==0xe8fe:
                self.phase = self.cy
        if a in (0x35,0x46,0x47,0x48):
            self.timer.advance(self.cy)
            self.put(0x35,self.timer.flags)
            self.put(0x46,self.timer.counter)
            assert self.timer.ocr==[self.get(0x47),self.get(0x48)]
        return super().read(a)

    def write(self,a,v):
        if a==0x35:
            self.timer.clear(v,self.cy,'W1C')
        if a in (0x47,0x48):
            self.timer.write_ocr(a-0x47,v,self.cy)
        super().write(a,v)

    def boundary(self,pc):
        if pc==4*17:
            assert not self.trace
            self.cy = 5  # awake ATmega2560
        self.timer.advance(self.cy)
        assert not self.timer.flags&5
        if self.flag(7) and self.get(0x6e)&self.timer.flags&2:
            _,op,args,_ = self.img.code[self.trace[-1][0]]
            if prior.eligible(op,args,self.defer):
                assert self.selection is None and not self.get(0x6f)&2
                self.selection,self.resume = self.cy,pc
                self.timer.clear(2,self.cy,'vector')
                self.setflag(7,False)
                self.pushreturn(pc)
                self.cy += 5
                self.pc = 4*21
                return True
        return super().boundary(pc)

    def replay(self,mem,mode,left,k,delta,defer,device,cost):
        self.mem[:] = mem
        self.selection,self.defer = None,defer
        price = own(mode,left,delta)
        origin = MATCH[k]-price-250  # D=180, compare 70 after RETI
        self.put(0x46a,-400,4)
        self.put(0x208,51017-(40-origin)-40988,4)
        assert self.get(0x88,2)==40987 and self.get(0x20d)==15
        old = (213+(origin+581)//64+delta)%256
        b = 128 if k==15 else 192
        self.put(0x47,old)
        self.put(0x48,b)
        self.timer = device(8,64,origin%64,(213+origin//64)%256,(old,b))
        self.timer.flags = 2  # stale, masked A after a long hold
        self.timer.pending[2] = 0
        self.vector(17)
        d = self.selection
        assert self.trace[0][:2]==(68,5) and self.trace[-1][:2]==(hand.RETURN,price+180)
        assert self.samples==[581,d+133]
        assert [pc for pc,t,_ in self.trace if t==d+180]==[self.resume]
        assert self.trace[-2][1]==self.cy-5
        for (p,t,_),(q,u,_) in zip(self.trace,self.trace[1:]):
            if q==84:
                assert u==d+5
                q,u = self.resume,d
            if u==d+180:
                assert q==self.resume and self.img.code[p][1]=='reti'
            if q==hand.RETURN:
                assert self.img.code[p][1]=='reti' and u==t+5
            else:
                assert u-t==cost(p,q),(p,q,u-t)
        rises = [(a,b) for a,b,_ in self.edges]
        assert rises==[('X',1),('X',0)]
        assert [v for _,a,v,t in self.events if a==hand.E]==([2,3] if mode=='carry' else [2])
        assert self.state()==(2+(mode=='carry'),0,70,0,1,0,7)
        assert self.get(COUNT)==left and not self.get(ACTIVE,2) and self.get(LINE+65+60,4)==0
        assert self.get(0x208,4)==51017-(40-origin) and self.get(0x20d)==15
        assert self.get(0x88,2)==self.phase+160 and origin+self.phase+161==MATCH[k]
        assert not self.symget('stepperWait',4) and not self.get(0x36)&2
        assert self.get(0x6f)==2 and self.cy==price+180
        flag, = [e for e in self.timer.events[2] if e>581]
        assert flag+origin==((origin+581)//64+1+min(delta,2))*64
        following = origin+self.timer.due(2)
        assert following==((origin+d+133)//64+42)*64
        return origin,origin+d,following


def windows():
    data = release.predecessors()
    result = {}
    for k in MATCH:
        lo,hi = data['at'+str(k)]['D']
        result[k] = (lo+3,hi+3)
    assert result=={15:(-8326,-7045),16:(-5318,-4485)}
    return result


def evaluate(root,inputs):
    _,img,ins,irq,edge = inputs
    path = root/'tools/task0032/avr_peripherals.py'
    pair.base.verify(path,prior.g.wait_window.c.TIMER)
    device = runpy.run_path(str(path))['NormalTimer']
    @lru_cache(None)
    def cost(p,q):
        return edge(ins,irq['cost'],irq['target'],(p,),(q,))
    assert img.addr('PrintLine::queue')==QUEUE
    assert interval.AUTO==419431 and interval.UNIT==8388608
    for p,d,t,sample in ((2,-1,180,133),(-2,1,183,136),(2,1,231,184),(-2,-1,231,184)):
        c = hand.Cpu(img,q=p,direction=d,armed=True)
        assert interval.compare(c,36)==(d if p*d>0 else 0)
        assert c.cy==t+2 and c.samples==[sample+2]
    # The compiler specialized away 'this'. Cover the full old OCR byte
    # for the first +1 booking. The nested replays sample both branches.
    start = img.find('ExtrusionOutput::startTimer(')
    assert start==0x2edac
    paths = set()
    for delta in range(256):
        c = hand.Cpu(img,q=2,direction=-1,delta=delta)
        c.setpair(24,2)
        c.r[22] = 5
        c.put(0x35,2)
        c.execute(start,masked=True)
        assert c.samples==[52] and c.cy==65+18*(delta>1)
        assert c.state()==(2,0,0,0,-1,0,7) and not c.get(0x35)
        assert (c.get(0x47)-c.get(0x46))%256==min(delta,2)
        paths.add(tuple(c.trace))
    assert len(paths)==2
    slot = planned(img)
    result,prices = {},{}
    n = 0
    for mode,left in product(MODES,(0,1)):
        mem = before(img,slot,mode,left)
        prices[mode+str(left)] = [own(mode,left,d) for d in (0,2)]
        for k in MATCH:
            rows = set()
            for delta,defer in product((0,1,2,10,255),(False,True)):
                c = Productive(img)
                rows.add(c.replay(mem,mode,left,k,delta,defer,device,cost))
                n += 1
            result[mode+str(left)+'@'+str(k)] = sorted(rows)
    assert n==120
    assert result['carry0@15']==[(-7925,-7157,-4352),(-7907,-7157,-4352)]
    assert result['carry1@15']==[(-7847,-7079,-4288),(-7829,-7079,-4288)]
    gaps = {MATCH[int(name[-2:])]-d for name,rows in result.items() for _,d,_ in rows}
    assert gaps=={1051,1052,1117,1129,1130,1195}
    return dict(period=TOTAL,oldOcr=256,own=prices,direction=180,pulse=231,distances=sorted(gaps),
                originalWindows=windows(),cases=n,rows=result)


def check(root,*paths,jobs=4):
    sources = activation.owners.check(root)
    rows = pair.collect(root,*paths,jobs=jobs,evaluate=evaluate)
    assert len(rows)==len(pair.ORDER) and all(row==rows[0] for row in rows)
    per,pcs = rows[0]
    assert {activation.MOVE,0x2d65e,0x2ee12,0xd8cc,0xe8fa}<=set(pcs)
    return dict(source=sources['source'],builds=list(pair.ORDER),perImage=per,
                distinctFetchedAddresses=len(pcs),conditional=True,preparedZ=True,
                runHistory=False,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
