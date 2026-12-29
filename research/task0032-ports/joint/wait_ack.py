"""X44: how much older TX can survive the controller's own foreground work?"""
from argparse import ArgumentParser
from bisect import bisect_left
from hashlib import sha256
from heapq import heappop, heappush
import json
from pathlib import Path
import struct
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_grant_pair as pair
g = pair.g
FRAME = g.tx.FRAME
PID_CALL = 0x2bf78
RENEW = 0xe4d4
START = 0x2b740
INIT = 0x2b360


def missed(points,n,span=FRAME):
    """Minimum uncovered points after n freely placed closed windows.

    At each rightmost point, either omit it or end one interval there.
    A window represents a TX selection and the time until UDRE is ready
    again, projected onto foreground-only time.
    """
    if any(type(x) is not int or x<0 for x in (n,span,*points)):
        raise ValueError('Expected nonnegative integer clocks and count')
    if any(x>=y for x,y in zip(points,points[1:])):
        raise ValueError('Expected strictly increasing instruction times')
    left = [bisect_left(points,t-span) for t in points]
    prev = list(range(len(points)+1))
    out = [prev[-1]]
    for _ in range(n):
        cur = [0]
        for j in left:
            cur.append(min(cur[-1]+1,prev[j]))
        out.append(cur[-1])
        prev = cur
    return out


def shortest(img,number,target):
    """Shortest vector path, allowing every branch and omitting callees."""
    queue = [(5,4*number)]
    visited = set()
    while queue:
        spent,pc = heappop(queue)
        if pc in visited:
            continue
        visited.add(pc)
        width,op,args,comment = img.code[pc]
        after = pc+width
        if op=='reti':
            return spent+5
        if op in ('rjmp','jmp') or op.startswith('br'):
            assert op!='break'
            dest = target(','.join(args)+' ; '+comment)
            heappush(queue,(spent+(3 if op=='jmp' else 2),dest))
            if not op.startswith('br'):
                continue
        if op in ('sbic','sbis','sbrc','sbrs','cpse'):
            skip = img.code[after][0]
            assert skip in (2,4)
            heappush(queue,(spent+1+skip//2,after+skip))
        assert op not in ('ret','ijmp','eijmp','icall','eicall','rcall')
        # Count only a single cycle for CALL, with a normal return and
        # no callee clocks. No nested interrupt is charged to its parent.
        cost = 2 if op in ('ld','st','ldd','std','lds','sts','push','pop',
                           'sbi','cbi','adiw','sbiw') else 1
        heappush(queue,(spent+cost,after))
    raise ValueError('No vector return')


def lower_bound(own,stolen,limit,lower):
    """Necessary clocks if elapsed <= limit. Charge cheapest sources first."""
    assert min(lower[i] for i in (17,21,22))==lower[21]>lower[23]>lower[25]
    # Three retained receive bytes plus every possible frame end. One
    # pending overflow plus every possible wrap, even at the endpoints.
    rx = min(stolen,3+1+limit//FRAME)
    overflow = min(stolen-rx,1+1+limit//16384)
    return own+rx*lower[25]+overflow*lower[23]+(stolen-rx-overflow)*lower[21]


def eligible(img,trace):
    # Discard the first boundary, every masked instruction and the
    # instruction following SEI or an SREG write. A stolen opportunity
    # includes the instruction resumed after the higher vector's RETI.
    for (prev,_,_),(pc,t,on) in zip(trace,trace[1:]):
        if not on:
            continue
        _,op,args,_ = img.code[prev]
        if op=='sei' or (op=='out' and int(args[0],0)==0x3f):
            continue
        assert op not in ('reti','bset')
        yield t


class Controller(g.core(g.wait_train.Train)):
    """Single linked foreground path, with no pending foreground work inserted."""
    channels = 2

    def boundary(self,pc):
        if pc==g.base.RETURN:
            raise g.base.cold_boot.Done
        if pc==PID_CALL:
            assert self.flag(7) and self.r[22]>0
            self.callsizes.append((self.r[24],self.r[22]))
            self.renew = None
        if pc==g.CLI:
            ch = len(self.callsizes)-1
            assert self.flag(7) and self.get(0x88c+ch)==31
            self.starts.append(self.cy)
        if pc==g.GAP:
            self.lengths.append(self.cy-self.starts[-1])
            assert self.flag(7) and self.renew is not None
            if len(self.lengths)==self.channels:
                self.visited.append((pc,self.cy,1))
                raise g.base.cold_boot.Done
        self.visited.append((pc,self.cy,self.flag(7)))

    def write(self,a,v):
        assert a not in (0x524,0x525,0x66a,0x66b,g.tx.B,g.tx.UDR)
        super().write(a,v)

    def initialize(self,a):
        # Use the linked updateTempControlVars, including negative windup limit.
        self.setpair(24,a)
        self.pushreturn(g.base.RETURN)
        self.visited = []
        try:
            self.run(INIT)
        except g.base.cold_boot.Done:
            pass
        assert self.pc==g.base.RETURN
        top = self.get(a+36)
        limits = min(top,self.get(a+22)),-min(top,self.get(a+23))
        assert struct.unpack_from('<ff',self.mem,a+37)==limits

    def setup(self,history):
        self.setflag(7,True)
        self.put(0x45c,0x7878,2)  # prepared bed limits
        self.put(0x4a9,2500,4)
        self.put(0x89a,0x2a1,2)
        for a in (0x4bd,0x88f,0x7c3,0x4d6):
            self.put(a,1)
        self.put(0x128,9000,2)
        self.put(0x71,6)
        self.put(0x4fe,3)
        self.put(0x17d6,0xd39a6c51,4)
        for i in range(2):
            self.put(0x7ec+i,91)
            self.put(0x98+2*i,7000,2)
            a = self.get(0x4a4+2*i,2)
            assert a==(0x2be,0x358)[i] and self.get(a)==i
            self.mem[a+10:a+14] = struct.pack('<f',(200,60)[i])
            self.initialize(a)
            self.put(a+63,self.get(a+1))
            self.put(a+64,self.get(a+36))
            if history!='first':
                self.put(a+14,2400,4)
                self.put(a+45,1)
                self.mem[a+46:a+54] = struct.pack('<ff',(75.48361206054688,56.11382293701172)[i],
                                                  0 if history=='steady' else 1)
            self.put(0x87d+i,1)
            self.put(0x880+2*i,(2950,3456)[i],2)
            self.put(0x871+4*i,2480,4)
            self.put(0x88c+i,3)
            self.put(0x886+2*i,480+512*i,2)

    def profile(self,history):
        self.setup(history)
        self.cy = 0
        self.setflag(7,True)
        self.pushreturn(g.base.RETURN)
        self.renew = None
        self.visited,self.callsizes,self.starts,self.lengths = [],[],[],[]
        try:
            self.run(START)
        except g.base.cold_boot.Done:
            pass
        assert self.pc==g.GAP and self.lengths==([381,392] if self.channels==2 else [368])
        assert [x for x,v in self.callsizes]==list(range(self.channels)) and not self.get(0x809)
        assert [self.get(0x7ec+i) for i in range(self.channels)]==[v for x,v in self.callsizes]
        assert self.get(0x71)==(6 if self.channels==2 else 2)
        assert self.get(0x88b+self.channels)==5
        return self.visited


def cutoff(deadline,now,lease=12500):
    """From beginning of the previous two-cycle LDS through the later boundary."""
    if not (0<=deadline<=65535 and 0<=now<=65535 and 0<lease<65536):
        raise ValueError('Timer3 range')
    steps = (now-(deadline-lease))&65535
    if steps>=lease:
        raise ValueError('Need an uninterrupted, still active grant')
    return (steps+1)*256-1+2


def evaluate(root,inputs):
    _,img,ins,irq,edge = inputs
    assert img.find('Extruder::manageTemperatures()')==START
    assert img.find('TemperatureController::updateTempControlVars')==INIT
    assert img.find('HAL::setHeaterDuty(')==g.BEGIN
    assert img.addr('tempController')==0x4a4 and img.addr('heatedBedController')==0x358
    assert img.addr('TemperatureController::bedLimit_')==0x45c
    assert ins[RENEW][1]=='lds' and ins[RENEW][2].lower().startswith('r14,0x0094'),ins[RENEW]
    assert g.tx.RING==0x62a and g.tx.HEAD==0x66a and g.tx.TAIL==0x66b
    assert FRAME==640 and img.addr('UsbSerial::tx_')==0x62a
    assert img.find('__vector_26')==0x29ef0
    g.base.verify(root/'Repetier/HAL.cpp',
        '854d750277444aa849055d4e57768ff2ce4964b34dfe21ecd80cdef3b25601a5')
    g.base.verify(root/'Repetier/TemperatureControl.cpp',
        '86e06f13126da30158852094a28091155e7099817e2a8340c8d55bb5bc090cb5')
    lower = {v:shortest(img,v,irq['target']) for v in (17,21,22,23,25)}
    assert lower=={17:149,21:121,22:232,23:80,25:66}
    limit = cutoff(14400,2000)
    assert limit==25857
    results = {}
    for history in ('first','steady','slope'):
        c = Controller(img)
        trace = c.profile(history)
        for u,v in zip(trace,trace[1:]):
            assert v[1]-u[1]==edge(ins,irq['cost'],irq['target'],u,v),(u,v,ins[u[0]])
        hot,bed = [t for p,t,on in trace if p==RENEW]
        assert c.get(0x98,2)==2000+(hot+1)//256+12500
        assert [(p,on) for p,t,on in trace if p==RENEW]==[(RENEW,0)]*2
        assert c.starts[0]<hot<c.starts[1]<bed
        avail = list(eligible(img,trace))
        parts = {}
        for label,origin,end in [('hotend',0,c.starts[0]),('bed',0,c.starts[1]),
                                 ('renewal',hot,c.starts[1])]:
            points = [t-origin for t in avail if origin+FRAME<t<end]
            count = missed(points,24)
            parts[label] = dict(own=end-origin,points=len(points),missed=count,
                                ifWithinLimit=[lower_bound(end-origin,n,limit,lower) for n in count])
        results[history] = dict(parts=parts,calls=c.callsizes,grants=c.lengths,
                trace=sha256(json.dumps(trace,separators=(',',':')).encode()).hexdigest())
    for name,row in results.items():
        values = row['parts']['renewal']['ifWithinLimit']
        n = max(k for k,t in enumerate(values) if t>limit)
        assert n==dict(first=8,steady=9,slope=11)[name] and values[n+1]<=limit
        assert values[n]==dict(first=39053,steady=36129,slope=32996)[name]
        row['disabledThrough'] = n
        row['necessaryAtRenewal'] = {str(rem):n+1+rem for rem in (0,2,5,6)}
    return dict(results=results,minimumVector=lower,elapsedLimit=limit)


def check(root,*paths,jobs=4):
    rows = pair.collect(root,*paths,jobs=jobs,evaluate=evaluate)
    assert len(rows)==len(pair.ORDER) and all(r==rows[0] for r in rows)
    first,pcs = rows[0]
    assert {INIT,START,PID_CALL,g.BEGIN,g.CLI,RENEW,0x1f546}<=set(pcs)
    return dict(builds=list(pair.ORDER),distinctFetchedAddresses=len(pcs),perImage=first,
                conditional=True,prepared=True,runHistory=False,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('source')
    parser.add_argument('images',nargs=4,metavar='ZIP')
    parser.add_argument('--jobs',type=int,default=4)
    args = parser.parse_args()
    print(json.dumps(check(args.source,*args.images,jobs=args.jobs),sort_keys=True))
