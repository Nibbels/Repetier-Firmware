"""X44. Linked V2 receive pump and TX service between two regular ACKs."""
from argparse import ArgumentParser
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_column as column, wait_packet as packet

ack,pair,tx = column.ack,column.pair,column.tx
boot = tx.w.cold_boot
LINES = range(16,22)
SIZE = 22
PACKETS = packet.pkt.packets()
SERIAL,MODE,FRAME,QUEUE = 0x20f,0x4de,0x724,0x1690
RX,RX_HEAD,RX_TAIL = 0x526,0x626,0x627
PUMP,READ,HEAD,STORE = 0x1037c,0xf4ac,0x2a02a,0xf65e
PRICES = tuple((span,mode) for span in column.SPAN for mode in column.MODES)


def reply(line):
    return ('ok %d\r\n'%line).encode()


class Visit(boot.boot_cpu()):
    def boundary(self,pc):
        if pc==tx.w.RETURN:
            raise boot.Done
        self.trace.append((pc,self.cy,self.flag(7)))

    def write(self,a,v):
        if a in (RX_TAIL,tx.HEAD):
            self.events.append((a,v,self.trace[-1][0],self.cy))
        assert a not in (RX_HEAD,tx.UDR,tx.TAIL)
        super().write(a,v)

    def setup(self,line,i,j,slot=0,count=1,marker=0,deadline='same',tail=0,
              ring=0,offset=None):
        if line not in LINES or not 0<=i<j<=SIZE or not 0<=tail<=7:
            raise ValueError('Bad packet fragment')
        data = PACKETS[line-15]
        assert len(data)==SIZE and int.from_bytes(data[4:6],'little')==line
        self.events,self.trace = [],[]
        self.setflag(7,True)
        self.put(SERIAL,line-1,4)
        self.put(SERIAL+4,line-1,4)
        self.put(SERIAL+17,1)
        self.put(MODE,2)
        assert self.get(SERIAL+16)==255
        self.put(QUEUE+90,(slot-count)%2)
        self.put(QUEUE+91,slot)
        self.put(QUEUE+92,count)
        self.put(0x4ca,marker)
        self.put(0x4e3+6,int(deadline!='idle'))
        self.put(0x4e3+4,tail+int(deadline=='new'),2)
        self.put(tx.B,0xb8 if tail<7 else 0x98)
        self.put(tx.HEAD,(ring+7)&63)
        self.put(tx.TAIL,(ring+tail)&63)
        self.put(0x524,7,2)
        for k,b in enumerate(reply(line-1)):
            self.put(tx.RING+((ring+k)&63),b)
        self.put(FRAME,i)
        self.put(FRAME+1,SIZE if i==0 or i>=4 else 0)
        self.put(FRAME+2,1)
        self.mem[FRAME+5:FRAME+5+i] = data[:i]
        base = 68+(line-15)*SIZE if offset is None else offset
        for k,b in enumerate(data):
            self.put(RX+((base+k)&255),b)
        self.put(RX_TAIL,(base+i)&255)
        self.put(RX_HEAD,(base+j)&255)

    def execute(self,cycles):
        start = len(self.trace)
        self.pushreturn(tx.w.RETURN)
        try:
            self.run(PUMP)
        except boot.Done:
            pass
        assert self.pc==tx.w.RETURN and self.sp==0x21ff and not self.return_stack
        path = self.trace[start:]+[(tx.w.RETURN,self.cy,1)]
        for (p,t,_),(q,u,_) in zip(path,path[1:]):
            assert u-t==cycles(p,q),(p,t,q,u)


def fragment(img,cycles,line,i,j,**kw):
    c = Visit(img)
    c.setup(line,i,j,**kw)
    rx,head = c.get(RX_TAIL),c.get(tx.HEAD)
    slot,count = c.get(QUEUE+91),c.get(QUEUE+92)
    c.execute(cycles)
    pop = [(a,b,pc) for a,b,pc,t in c.events if a==RX_TAIL]
    assert pop==[(RX_TAIL,(rx+k+1)&255,STORE) for k in range(j-i)]
    assert c.get(RX_TAIL)==c.get(RX_HEAD)
    assert c.get(QUEUE+92)==count+(j==SIZE) and c.get(MODE)==2
    assert c.get(SERIAL,4)==line-1+(j==SIZE)
    assert not c.get(0x4f0) and not c.get(tx.FLAGS)
    assert bytes(c.mem[FRAME+5:FRAME+5+j])==PACKETS[line-15][:j]
    publish = [(b,pc,t) for a,b,pc,t in c.events if a==tx.HEAD]
    if j==SIZE:
        assert c.get(FRAME)==0 and c.get(QUEUE+91)==1-slot
        assert c.get(QUEUE+45*slot+4,4)==line and c.get(QUEUE+45*slot+8,2)==1
        assert bytes(c.get(tx.RING+((head+k)&63)) for k in range(7))==reply(line)
        end = next(t for p,t,f in c.trace if p==HEAD+4)
        assert publish==[((head+7)&63,HEAD,end)]
    else:
        assert not publish and c.get(FRAME)==j and c.get(QUEUE+91)==slot
        end = c.cy
    return [(p,t,f) for p,t,f in c.trace if t<end],end


def project(img,trace,end,last):
    """Keep the shortest distances between common foreground opportunities."""
    starts = [t for p,t,f in trace if p==0xd4c0]
    stops = [t for p,t,f in trace if p==0xd476]
    assert len(starts)==len(stops)==(1 if last else 2)
    assert [b-a for a,b in zip(starts,stops)]==[31]*len(starts)
    assert (READ,332,1) in trace
    pts = []
    for t in ack.eligible(img,trace):
        if any(a<=t<b for a,b in zip(starts,stops)):
            continue
        floor = t-12*sum(b<=t for b in stops)
        if floor>column.FRAME:
            pts.append(floor)
    return pts,end-12*len(starts)


def required(points,upper):
    """Lower bound on TX writes while any of the old seven bytes remain."""
    if type(upper) is not int or upper<column.FRAME:
        raise ValueError('Bad visit budget')
    if not all(column.FRAME<p<upper for p in points):
        raise ValueError('Bad eligible point')
    costs = []
    for span in column.SPAN:
        missed = ack.missed(points,6,span)
        for mode in column.MODES:
            costs.append(next((k for k,m in enumerate(missed)
                               if m<=column.bound(upper,k,mode)[1]),7))
    return tuple(costs)


def minimum(edges,size=SIZE):
    """All partitions into productive visits. Other visits can be omitted."""
    if type(size) is not int or not 1<=size<=SIZE:
        raise ValueError('Bad packet size')
    best,ways = [(0,())],[1]
    for j in range(1,size+1):
        opts = []
        for i in range(j):
            value = edges[i,j]
            if type(value) is not int or value<0:
                raise ValueError('Bad edge')
            opts.append((best[i][0]+value,best[i][1]+(j,)))
        best.append(min(opts))
        ways.append(sum(ways))
    assert ways[-1]==2**(size-1)
    return best[-1]


def direct(img,cycles):
    """Two immediate successful reads. Vary only the synthetic retired count."""
    rows = []
    for retired in range(8):
        c = Visit(img)
        c.setup(16,0,22,count=0)
        c.put(tx.B,0x98)
        c.put(tx.HEAD,0)
        c.put(0x524,0,2)
        c.mem[RX+112:RX+134] = PACKETS[2]
        c.put(RX_HEAD,134)
        c.execute(cycles)
        assert c.get(RX_TAIL)==112 and c.get(tx.HEAD)==7 and c.get(tx.B)==0xb8
        # A controlled state change, not a series of physically timed IRQs.
        c.put(tx.TAIL,retired)
        if retired==7:
            c.put(tx.B,0x98)
        c.execute(cycles)
        assert c.get(RX_TAIL)==134 and c.get(QUEUE+92)==2
        assert bytes(c.mem[tx.RING:tx.RING+14])==reply(16)+reply(17)
        a,b = [t for addr,v,p,t in c.events if addr==tx.HEAD]
        assert (HEAD,a-2,1) in c.trace and (HEAD,b-2,1) in c.trace
        rows.append(b-a)
    assert rows==[5090]+[5084]*6+[4947]
    return rows


def variants(img,cycles):
    """Witness the alternative deadline, queue, marker and ring branches."""
    for i,j in ((0,1),(4,5),(0,22),(21,22)):
        base,end = fragment(img,cycles,17,i,j)
        for deadline,delta in (('idle',12),('new',6),('same',0)):
            for slot in (0,1):
                trace,t = fragment(img,cycles,17,i,j,deadline=deadline,slot=slot,
                                   count=slot,marker=j-i,ring=53,offset=250,tail=6)
                assert t==end-delta+2*(j-i)+slot*(j==SIZE)
                assert (READ,332-delta,1) in trace
                assert sum(p==0xf66a for p,u,f in trace)==j-i
                assert sum(p==0x10292 for p,u,f in trace)==slot*(j==SIZE)
                def common(path):
                    skip = False
                    for pc,u,f in path:
                        if pc==0xd4c0:
                            skip = True
                        if pc==0xd476:
                            skip = False
                        if not skip and pc not in (0xf66a,0xf66c,0x10292):
                            yield pc,f
                assert list(common(base))==list(common(trace))


def evaluate(root,inputs):
    _,img,ins,irq,edge = inputs
    @lru_cache(None)
    def cycles(p,q):
        return edge(ins,irq['cost'],irq['target'],(p,),(q,))
    assert img.symbols['GCodeInput::readFromSerial()']==PUMP
    assert img.symbols['GCodeInput::readFrame()']==READ
    assert img.code[HEAD][:3]==(4,'sts',('0x066A','r25'))
    assert img.code[STORE][:3]==(4,'sts',('0x0627','r24'))
    assert img.addr('UsbSerial::rx_')==RX
    for path,digest in (
            ('UsbSerial.h','013076ba89b00bc279577cef0eba39d069917f069aead02910cf2983a457437d'),
            ('BinaryFrame.h','0c681dc0c090503cb3f49d9d0835e28b78ff31b719616eba46efc12f0e24efd4'),
            ('GCodeFields.h','a6d9604b2e3a7fde4ca7d961983428ce84dfa55474579a42d0681ec82a70f23f'),
            ('ResendEnvelope.h','b026afbe27011345e1f5ede1b487d49ee8736e5392c74d31cdbba6a6e1bc2ef5')):
        tx.w.verify(root/'Repetier'/path,digest)
    variants(img,cycles)
    trials = direct(img,cycles)
    costs,frame = {},{}
    rows = {}
    digest = sha256()
    # Nonterminal chunks inspect the common binary header, not payload values.
    for line in LINES:
        for j in (range(1,SIZE+1) if line==LINES.start else (SIZE,)):
            for i in range(j):
                trace,end = fragment(img,cycles,line,i,j)
                pts,low = project(img,trace,end,j==SIZE)
                prices = required(pts,end+2*(j-i)+(j==SIZE))
                costs[i,j] = prices+(low,)
                # Even if the old TX drains, keep the obligatory readFrame
                # work. On a partial visit drop its epilogue and later polls.
                frame[i,j] = ((end if j==SIZE else next(t for p,t,f in trace if p==0xf512))-332)
                digest.update(json.dumps([line,i,j,end,pts,prices],separators=(',',':')).encode())
                if i==0 and j==SIZE:
                    whole = low
        allpaths = [minimum({p:row[k] for p,row in costs.items()})
                    for k in range(len(PRICES)+1)]
        floor,path = allpaths.pop()
        assert (floor,path)==(whole,(SIZE,))
        empty,length = fragment(img,cycles,line,0,SIZE,tail=7)
        assert (READ,189,1) in empty and length==floor-320+189
        assert minimum(frame)==(length-189,(SIZE,))
        assert [x for x,path in allpaths]==[7,7-(line>=20),7,7]
        rows[line] = dict(minPumpWithOldTX=floor,fromFrame=floor-320,minPump=length,
                          writes=allpaths,oneVisit=costs[0,SIZE][:-1])
    return dict(lines=rows,direct=trials,profiles=PRICES,partitions=2**21,
                chunks=SIZE*(SIZE-1)//2+len(LINES)*SIZE,budgetHash=digest.hexdigest())


def check(root,*paths,jobs=4):
    rows = pair.collect(root,*paths,jobs=jobs,evaluate=evaluate)
    assert len(rows)==len(pair.ORDER) and all(row==rows[0] for row in rows)
    first,pcs = rows[0]
    assert {PUMP,READ,HEAD,STORE,0xd4c0,0x10292,0xf66a}<=set(pcs)
    return dict(builds=list(pair.ORDER),distinctFetchedAddresses=len(pcs),perImage=first,
                conditional=True,prepared=True,runHistory=False,physicalAcceptance=False,
                releaseProof=False)


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('source')
    parser.add_argument('images',nargs=4,metavar='ZIP')
    parser.add_argument('--jobs',type=int,default=4)
    args = parser.parse_args()
    print(json.dumps(check(args.source,*args.images,jobs=args.jobs),sort_keys=True))
