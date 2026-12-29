"""X44. Space for ACK17 with two processing notices and no intervening TX."""
from functools import lru_cache
from pathlib import Path
import json
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_ackgap as gap, wait_creditflow as flow, wait_preheat as pre

tx,pair = gap.tx,gap.pair
CAP = 63
KEEP,WRITE,DEFER = 0xf40c,0x2a05a,0xf13c
PENDING,PUBLISHED = 0x4f0,0x524
NOTICE = pre.BUSY
CASES = ((7,0),(11,0),(11,2),(11,3))


def space(old,first,second):
    """Post-publication demands. Only the successful prefixes can be used."""
    if any(type(n) is not int or not 0<=n<=CAP for n in (old,first,second)):
        raise ValueError('Expected software occupancy or additional output in bytes')
    n16 = old+first+len(pre.A16)
    n17 = n16+second+len(pre.A17)
    return dict(ack16=n16,before=n17-len(pre.A17),ack17=n17,
                fits=n17<=CAP,extraLimit=CAP-old-len(pre.A16+pre.A17))


def window(line):
    """LF for n-5 was written before n could be sent."""
    if type(line) is not int or line not in flow.ACK:
        raise ValueError('Not a V2 host packet')
    return sum(len(flow.ACK[i]) for i in range(max(flow.FIRST,line-4),line+1))


def credit():
    flow.geometry()
    for pauses in ({},dict.fromkeys(flow.PACKETS,100000)):
        sent = flow.host(pauses)
        assert tuple(sent)==tuple(range(15,274))
    sizes = [window(i) for i in sent]
    assert sizes[:5]==[7,14,21,28,35] and sizes[4:85]==[35]*81
    assert sizes[85:90]==[36,37,38,39,40] and sizes[90:]==[40]*169
    return dict(packets=len(sizes),maximum=max(sizes),first=15+sizes.index(max(sizes)),
                remaining=CAP-max(sizes))


class Trial(gap.Visit):
    sending = False

    def write(self,addr,value):
        if self.sending and addr in (tx.UDR,tx.TAIL):
            self.output.append((addr,value))
            return super(gap.Visit,self).write(addr,value)
        return super().write(addr,value)

    def call(self,pc,cycles,arg=0):
        self.trace = []
        self.cy = 0
        self.setflag(7,not self.sending)
        if not self.sending:
            self.r[24],self.r[25] = arg,0
        self.pushreturn(tx.w.RETURN)
        try:
            self.run(pc)
        except gap.boot.Done:
            pass
        assert self.pc==tx.w.RETURN and self.sp==0x21ff and not self.return_stack and self.flag(7)
        path = self.trace+[(tx.w.RETURN,self.cy,1)]
        for (p,t,_),(q,u,_) in zip(path,path[1:]):
            if self.sending and q==tx.w.RETURN:
                assert p==0x29f30 and u-t==5
            else:
                assert u-t==cycles(p,q)
        return self.r[24]

    def notice(self,cycles):
        # Force the age test independently. No claim that 2 s elapsed.
        self.put(gap.SERIAL+12,(-2000)&0xffffffff,4)
        self.call(KEEP,cycles,1)
        assert self.get(gap.SERIAL+12,4)==0

    def retire(self,cycles,ring,b):
        self.output,self.sending = [],True
        self.call(4*26,cycles)
        self.sending = False
        assert self.cy+5==74 and self.output==[(tx.UDR,b),(tx.TAIL,(ring+1)&63)]


def trial(img,cycles,ring,old,extra):
    c = Trial(img)
    c.setup(16,0,22,count=0,ring=ring)
    c.mem[gap.RX+112:gap.RX+134] = gap.PACKETS[2]
    c.put(gap.RX_HEAD,134)
    prefix = (b'ok\r\n'+gap.reply(15))[-old:]
    assert len(prefix)==old
    for i,b in enumerate(prefix):
        c.put(tx.RING+((ring+i)&63),b)
    c.put(tx.HEAD,(ring+old)&63)
    c.put(PUBLISHED,ring+old,2)
    c.put(0x4e3+4,ring,2)
    def verify(data,retired=0):
        assert c.get(tx.HEAD)==(ring+len(data))&63 and c.get(tx.TAIL)==(ring+retired)&63
        assert c.get(PUBLISHED,2)==ring+len(data)
        assert c.get(tx.B)==0xb8 and not c.get(tx.FLAGS)
        assert bytes(c.get(tx.RING+((ring+i)&63)) for i in range(retired,len(data)))==data[retired:]
    c.notice(cycles)
    c.call(gap.PUMP,cycles)
    prefix += NOTICE+pre.A16
    verify(prefix)
    assert c.get(gap.RX_TAIL)==112 and c.get(gap.QUEUE+92)==1 and not c.get(PENDING)
    c.notice(cycles)
    for _ in range(extra):
        c.call(WRITE,cycles,ord('x'))
    prefix += NOTICE+b'x'*extra
    verify(prefix)
    demand = space(old,len(NOTICE),len(NOTICE)+extra)
    assert len(prefix)==demand['before']
    before = bytes(c.mem[tx.RING:tx.RING+64])
    c.call(gap.PUMP,cycles)
    assert c.get(gap.SERIAL,4)==17 and c.get(gap.RX_TAIL)==134
    assert c.get(gap.QUEUE+92)==2 and c.get(gap.QUEUE+45+4,4)==17
    failed = not demand['fits']
    assert c.get(PENDING)==failed and c.call(DEFER,cycles)==failed
    if failed:
        assert len(prefix)==57 and c.get(PENDING-4,4)==17
        verify(prefix)
        assert bytes(c.mem[tx.RING:tx.RING+64])==before
        c.retire(cycles,ring,prefix[0])
        c.call(gap.PUMP,cycles)
        assert c.get(gap.RX_TAIL)==134 and c.get(gap.QUEUE+92)==2
        assert not c.get(PENDING) and not c.call(DEFER,cycles)
    verify(prefix+pre.A17,int(failed))
    heads = [(v,p) for a,v,p,t in c.events if a==tx.HEAD]
    sites = [0x2a09e]*18+[gap.HEAD]+[0x2a09e]*(18+extra)+[gap.HEAD]
    head = (ring+old)&63
    for (v,p),site in zip(heads,sites,strict=True):
        head = (head+(7 if site==gap.HEAD else 1))&63
        assert (v,p)==(head,site)
    return dict(**demand,initial=old,controlBytes=extra,retired=int(failed))


def evaluate(root,values):
    _,img,ins,irq,edge = values
    @lru_cache(None)
    def cycles(p,q):
        return edge(ins,irq['cost'],irq['target'],(p,),(q,))
    for name,p in (('GCodeInput::keepAlive(FirmwareState)',KEEP),
                   ('GCodeInput::dispatchDeferred()',DEFER),('UsbSerial::write(unsigned char)',WRITE),
                   ('GCodeInput::readFromSerial()',gap.PUMP)):
        assert img.symbols[name]==p
    assert img.addr('(anonymous namespace)::pendingAck')+4==PENDING
    assert img.addr('UsbSerial::txPublished_')==PUBLISHED
    rows = []
    for old,extra in CASES:
        results = [trial(img,cycles,ring,old,extra) for ring in range(64)]
        assert all(r==results[0] for r in results)
        rows.append(results[0])
    assert [r['ack17'] for r in rows]==[57,61,63,64]
    return dict(positions=64,cases=rows,runs=len(rows)*64)


def check(root,*paths,jobs=4):
    if not __debug__ or len(paths)!=4:
        raise ValueError('Need active assertions and four images')
    root = Path(root).resolve()
    digest = pre.sources(root)
    files = flow.job.sense.sources(root)
    ordered = flow.job.mesh.ordered
    ordered(files,'GCode.h','enum FirmwareState { NotBusy = 0,','Processing,','Paused,')
    ordered(files,'GCodeInput.cpp','struct PendingAck','if(!pending)return true;',
            'if(!UsbSerial::tryWriteSpan(reply,uint8_t(end-reply)))return false;',
            'pending=false;return true;', 'void GCodeInput::keepAlive(', 'PSTR("busy: processing")',
            'bool GCodeInput::dispatchDeferred()', 'return pendingAck.pending ||',
            'void serviceActiveTransportTx()', 'pendingAck.service();')
    ordered(files,'UsbSerial.cpp','bool UsbSerial::tryWriteSpan(', 'if (count > free) return false;',
            'tx_.bytes[head] = uint8_t(*bytes++);', 'tx_.head = head;', 'armTransmit(tx_.tail, head);')
    assert len(NOTICE)==18 and pre.A16==gap.reply(16) and pre.A17==gap.reply(17)
    rows = pair.collect(root,*paths,jobs=jobs,evaluate=evaluate)
    assert len(rows)==4 and all(r==rows[0] for r in rows)
    per,pcs = rows[0]
    assert {KEEP,DEFER,WRITE,gap.PUMP,gap.HEAD,0x2a09e,0x29f3c}<=set(pcs)
    return dict(source=digest,builds=list(pair.ORDER),perImage=per,distinctFetchedAddresses=len(pcs),
                credit=credit(),conditional=True,prepared=True,runHistory=False,
                physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
