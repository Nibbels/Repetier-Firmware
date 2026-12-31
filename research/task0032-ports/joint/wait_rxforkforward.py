"""X44 #2995. Recompute the N238 continuation for every phase of one frame."""
from argparse import ArgumentParser
from contextlib import redirect_stdout
from hashlib import sha256
import json
from multiprocessing import get_context
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxforkfgboot as boot

win,C=boot.win,boot.tc.p.C
FRAME,START,OFFSET,TAIL=640,238,4974,1919
SHIFTS=range(-320,320)
FIRST={ms:C+boot.FIRST+ms*16000 for ms in (275,500)}
LAST={275:243,500:252}


class Quiet:
    def write(self,s):
        return len(s)

    def flush(self):
        pass


def rephase(cpu,delta):
    """No byte completed yet. Move the five waiting packets as a single train."""
    ms=cpu.ms
    p=START-15
    if (type(delta) is not int or delta not in SHIFTS or cpu.fifo or len(cpu.sent)!=p+5 or len(cpu.acked)!=p
            or len(cpu.reads)!=OFFSET or len(cpu.received)!=OFFSET or len(cpu.host)!=110
            or cpu.mem[0xc0]&128 or cpu.cy>=FIRST[ms]+delta):
        raise ValueError('Different RX input')
    prev=cpu.sent[p-1][2]
    for j in range(p,p+5):
        n,lo,hi=cpu.sent[j]
        credit,ack=cpu.acked[j-5]
        start=max(prev,ack+FRAME)+(ms*16000+delta if j==p else 0)
        if (n!=j+15 or credit!=n-5 or lo+delta!=start or hi-lo!=22*FRAME or
                (j==p and cpu.pause_origin+ms*16000!=lo)):
            raise ValueError('Different credit or pause')
        cpu.sent[j]=(n,start,hi+delta)
        prev=hi+delta
    if prev!=cpu.ready_next+delta:
        raise ValueError('Unexpected wire end')
    cpu.ready_next=prev
    cpu.host=[(t+delta,b) for t,b in cpu.host]
    assert cpu.host[0][0]==FIRST[ms]+delta


def verify_wire(cpu,delta):
    """Rebuild the wire independently, including packets credited during this run."""
    prev=cpu.sent[START-16][2]
    wire=[]
    for j in range(START-15,LAST[cpu.ms]-14):
        n,lo,hi=cpu.sent[j]
        k,t=cpu.acked[j-5]
        begin=max(prev,t+FRAME)+(cpu.ms*16000+delta if j==START-15 else 0)
        buf=cpu.packets[j]
        if (n!=j+15 or k!=n-5 or lo!=begin or len(buf)!=22 or hi!=lo+22*FRAME):
            raise ValueError('Missing credit, gap or invalid packet interval')
        wire.extend((lo+(i+1)*FRAME,b) for i,b in enumerate(buf))
        prev=hi
    reads=cpu.reads[OFFSET:OFFSET+len(wire)]
    if (wire!=cpu.received[OFFSET:OFFSET+len(wire)] or wire!=[(t,b) for t,_,b in reads]
            or cpu.cy<prev+TAIL):
        raise ValueError('Incomplete RX')
    peak,index=max((r-t,i) for i,(t,r,_) in enumerate(reads))
    if not all(33<=r-t<1280 for t,r,_ in reads):
        raise ValueError('Missed UART deadline')
    return peak,index,prev+TAIL


CHECK={
    275:(27636184,'60788532db82114e83b387fd8d0d3fcd832c9a67a608cfc4647a9394fa848f0d'),
    500:(31271600,'5fad3b6e41a178d03e1a51abb576b3e8c1fca9b3424fc3372cbdd1955ea1001d'),
}


class Flight(win.watch.Pause):
    split=False
    limit=None

    def write(self,a,v):
        if self.limit is not None:
            if a in (0x4d0,0x4d1):
                self.posts.append((self.cy,a,v,self.pc))
            if a==0x168b and self.pc==0x3140c:
                self.claims.append((self.cy,256*self.mem[a+1]+v))
        super().write(a,v)

    def boundary(self,pc):
        if self.limit is not None:
            if self.cy==self.inspect:
                row,_=boot.record(self,pc)
                self.match=sha256(json.dumps(row,sort_keys=True).encode()).hexdigest()
            if self.cy>=self.limit:
                raise boot.boot.Captured
        elif self.split:
            if self.cy-C==boot.boot.motion.CUTS[self.ms][0]:
                assert self.pc==pc and not self.irq and not self.skip and self.flag(7)
                boot.record(self,pc)
                raise boot.boot.Captured
        act=super().boundary(pc)
        if act and not self.split and len(self.sent)==222:
            self.split=True
            self.reference=bytes(self.mem)
            for ms in FIRST:
                entry=win.snapshot(self)
                entry.ms=ms
                try:
                    entry.run(entry.pc,30000000)
                except boot.boot.Captured:
                    assert entry.cy-C==boot.boot.motion.CUTS[ms][0]
                    self.consume(entry)
                else:
                    raise AssertionError('Incomplete entry')
            raise boot.boot.Captured
        return act


def fly(src,delta):
    cpu=win.snapshot(src)
    rephase(cpu,delta)
    cpu.posts,cpu.claims=[],[]
    cpu.inspect=C+CHECK[cpu.ms][0] if not delta else None
    cpu.limit=FIRST[cpu.ms]+delta+(90000 if cpu.ms==275 else 512000)
    try:
        cpu.run(cpu.pc,1000000)
    except boot.boot.Captured:
        assert cpu.limit<=cpu.cy<=cpu.limit+5
        if not delta and cpu.match!=CHECK[cpu.ms][1]:
            raise ValueError("Unshifted output diverged")
        return cpu
    raise AssertionError('Incomplete continuation')


def active(src,cpu,first):
    """Match each of the 22 comparisons to an X rise. Identify both A pairs."""
    t=cpu.rows[17][len(src.rows[17]):][:22]
    a=cpu.rows[21][len(src.rows[21]):][:7]
    x=[r[0] for r in cpu.pulses[len(src.pulses):] if r[3] and not r[1] and r[2]]
    assert len(t)==22 and t[0][0]==src.t and len(x)>=22
    assert all(f<=s<=p<e for (f,s,e),p in zip(t,x[:22],strict=True))
    assert all(e<=f for (_,_,e),(f,_,_) in zip(t,t[1:]))
    assert [r-s for _,s,r in a]==[231,145,231,168,183,231,145]
    for i,j in ((6,0),(13,2),(20,4)):
        assert t[i][1]<=a[j][1]<a[j][2]<=t[i][2]
    assert [s for _,s,high,_ in cpu.e_edges[len(src.e_edges):] if high]==[1,1,-1]
    assert all(r[1]==0 for r in cpu.pulses[len(src.pulses):])
    assert [(addr,v) for _,addr,v,_ in cpu.posts]==[(0x4d0,1),(0x4d1,1)]
    return dict(stop8093=a[1][2]-first,return8100=t[13][2]-first,held=a[3][2]-first,
                flag8103=t[16][0]-first,return8106=t[19][2]-first,flag8108=t[21][0]-first)


def idle(src,cpu,through):
    """Read the actual Timer1 owners of the four warm-ups and the next line."""
    t=cpu.rows[17][len(src.rows[17]):]
    def flag(time):
        (f,)=(f for f,s,e in t if s<=time<e)
        return f-C
    claims=cpu.claims
    assert [p for _,p in claims]==[3171+65*i for i in range(1,6)]
    slots=[flag(time) for time,_ in claims]
    drops=[flag(time) for time,a,b,pc in cpu.depths[len(src.depths):] if b<a]
    assert drops==slots[:4] and all(q-p==100001 for p,q in zip(slots,slots[1:]))
    rises=[r for r in cpu.pulses[len(src.pulses):] if r[3]]
    assert len(rises)==1 and rises[0][1:3]==(0,True)
    pulse=rises[0][0]
    assert all(t>through for t,*_ in cpu.posts)
    assert all(t>=pulse for t,*_ in cpu.e_edges[len(src.e_edges):])
    assert slots[-1]<flag(pulse) and pulse>through
    return dict(firstWait=slots[0],active=slots[-1],nextX=flag(pulse),rise=pulse-C,
                lastByte=through-C-TAIL,margin=slots[-1]+C-through)


def inspect(src,delta):
    cpu=fly(src,delta)
    peak,index,through=verify_wire(cpu,delta)
    data=active(src,cpu,FIRST[275]+delta) if src.ms==275 else idle(src,cpu,through)
    return dict(peak=peak,packet=START+index//22,byte=index%22,**data)


def summarize(ms,rows):
    if set(rows)!=set(SHIFTS):
        raise ValueError('Missing phase')
    def pair(k):
        vals=[r[k] for r in rows.values()]
        return [min(vals),max(vals)]
    limits={k:pair(k) for k in rows[0] if k not in ('packet','byte')}
    worst=max(SHIFTS,key=lambda d:rows[d]['peak'])
    # Compare relative times only. The absolute Timer0 calendar stays fixed.
    other={}
    if ms==275:
        other=dict(lateHold=sum(r['held']>=51840 for r in rows.values()),
                   early8103=sum(r['flag8103']<59691 for r in rows.values()),
                   early8108=sum(r['flag8108']<81900 for r in rows.values()))
    return dict(count=len(rows),length=(LAST[ms]-START+1)*22,reference=rows[0],
                ranges=limits,worst=dict(delta=worst,**rows[worst]),
                digest=sha256(json.dumps(rows,sort_keys=True).encode()).hexdigest(),**other)


def initialize(src):
    # Fork inherits the read-only AVR image. Each run copies its own state.
    global entry
    entry=src


def phase(delta):
    return inspect(entry,delta)


def sweep(src,jobs):
    if jobs==1:
        return {delta:inspect(src,delta) for delta in SHIFTS}
    with get_context('fork').Pool(jobs,initializer=initialize,initargs=(src,)) as pool:
        return dict(zip(SHIFTS,pool.map(phase,SHIFTS),strict=True))


def run(*args,jobs=1):
    if not __debug__ or len(args)!=6 or jobs<1:
        raise ValueError('Expected six boot inputs with assertions enabled')
    out={}
    class Run(Flight):
        def consume(self,entry):
            rows=sweep(entry,jobs)
            out[entry.ms]=summarize(entry.ms,rows)
    with redirect_stdout(Quiet()):
        try:
            win.simulate(*args,None,Run)
        except boot.boot.Captured:
            assert set(out)==set(FIRST)
            return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                        rxProof=False,shifts=[min(SHIFTS),max(SHIFTS)],branches=out)
    raise AssertionError('Incomplete boot')


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('--jobs',type=int,default=1,help='parallel workers on systems supporting fork')
    parser.add_argument('inputs',type=Path,nargs=6)
    args=parser.parse_args()
    result=run(*(p.resolve() for p in args.inputs),jobs=args.jobs)
    print('WAIT_RXFORKFORWARD',json.dumps(result,sort_keys=True))
