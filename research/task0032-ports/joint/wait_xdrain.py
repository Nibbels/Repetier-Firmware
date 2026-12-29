"""X44. Sufficient complete X ledgers after the final TX publication."""
from concurrent.futures import ProcessPoolExecutor
from contextlib import redirect_stdout
from itertools import product
from pathlib import Path
import json
import sys
from unittest.mock import patch
from zipfile import ZipFile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_counts as w, wait_job_e as x, wait_live as live

pair,tx = x.pair,x.pair.g.tx
boot = tx.w.cold_boot
FRAME = x.FRAME
SPAN,BYTE = 0x2a02a,0x2a09e
A,B,O,R = 262,850,87,82
LIGHT = 467


def gate(span,second=B,firstGap=w.A_GAP):
    """Stop at A3, B3, O3, RX8 or selection 14, whichever comes first."""
    if any(type(n) is not int or n<0 for n in (span,second,firstGap)) or second>B:
        raise ValueError('Bad ledger budget')
    previous = (2,2,2,7)
    last = span+2*A+B+second+2*O+7*R
    # The first flag may be old. Two fresh B or O are separated by a period.
    earliest = (firstGap+w.A_GAP,w.carry.GRID,w.carry.WRAP,w.earliest(8))
    return dict(before=previous,last=last,earliest=earliest,margin=min(earliest)-last,
                excluded=last<min(earliest))


def separation(gap,span):
    """Age at the next ledger if a TX wins the very last opportunity."""
    if type(gap) is not int or type(span) is not int or not 0<=span<=gap:
        raise ValueError('Bad X separation')
    own = gap-span
    # A nested TX is absent from both lower bounds in the Timer1 graph.
    # From the UDR store through RETI it still adds at least 74-42 clocks.
    return dict(priorBusy=own,fromSelection=own+74,fromWrite=own+74-42,
                separated=own>FRAME and own+74-42>FRAME)


def windows(count,delay=0,initial=True):
    """Before disable, each complete ledger needs its own byte or initial UDR."""
    if (type(count) is not int or not 0<=count<=63 or type(delay) is not int
            or delay<0 or type(initial) is not bool):
        raise ValueError('Invalid ring, activation or UDR')
    return delay+int(initial)+count+1  # include the empty TX interrupt


def bound(pending,span,delay):
    """Two possible UDRIE states immediately after a nonempty publication."""
    if type(span) is not int or not 1<=span<=pending:
        raise ValueError('Invalid last publication')
    # A disabled transmitter had no previous software backlog.
    return max(windows(pending),windows(span,delay))


class Publication(boot.boot_cpu()):
    def boundary(self,pc):
        if pc==self.stop:
            raise boot.Done
        self.path.append(pc)

    def write(self,a,v):
        assert a in (tx.HEAD,0x524,0x525,tx.B)
        if a==tx.B:
            self.arm.append((self.path[-1],len(self.path)-1,v))
        super().write(a,v)

    def run_head(self,site,end,arm,delay,head,tail,on):
        self.path,self.arm,self.stop = [],[],end
        self.setflag(7,True)
        self.r[25] = head
        self.put(tx.TAIL,tail)
        self.put(tx.B,0xb8 if on else 0x98)
        self.put(0x524,65535,2)
        try:
            self.run(site,limit=20)
        except boot.Done:
            pass
        assert self.pc==end and self.path[0]==site and self.flag(7)
        assert self.get(tx.HEAD)==head and self.get(tx.TAIL)==tail
        assert self.get(0x524,2)==(65535 if site==SPAN else 0)
        if not on and head!=tail:
            assert self.arm==[(arm,delay,0xb8)]
        else:
            assert not self.arm
        assert self.get(tx.B)==(0xb8 if on or head!=tail else 0x98)


def publication(img):
    """Verify every comparison, including the already retired publication."""
    for site,end,arm,delay in ((SPAN,0x29fd8,0x2a040,7),(BYTE,0x2a0cc,0x2a0c8,13)):
        assert img.code[site][:3]==(4,'sts',('0x066A','r25'))
        assert img.code[arm][:3]==(4,'sts',('0x00C1','r24'))
        for head,tail,on in product(range(64),range(64),(False,True)):
            Publication(img).run_head(site,end,arm,delay,head,tail,on)
    assert img.code[0x29f16][1:3]==('andi',('r24','0xDF'))
    assert img.code[0x29f18][1:3]==('sts',('0x00C1','r24'))
    assert img.code[0x29f44][1:3]==('sts',('0x066B','r24'))
    # No E booking, UART write or rearm in the open ledger.
    for j in range(4):
        assert img.code[0x2d678+4*j][1:3]==('sts',(f'0x{0xa4e+j:04X}',f'r{24+j}'))
    return dict(spanDelay=7,byteDelay=13,paths=2*64*64*2)


def pwm(root,observer,archive):
    """Repeat the B pricing graph. Permit the full warm service and Timer3 retry."""
    original = w.pwm.tables
    found = []
    def inspect(rows,entry,reti,**kw):
        if not kw:
            for site in (0xe0c8,0xe102):
                cost = original(rows,entry,reti,blocked={site},test=None)[0]
                assert cost==(356,LIGHT,425,425)
                found.append(site)
        return original(rows,entry,reti,**kw)
    with redirect_stdout(sys.stderr),patch.object(w.pwm,'tables',inspect):
        _,sites = w.service(root,observer,archive)
    assert found==[0xe0c8,0xe102] and max(w.pwm.timer.B[0])==B
    return sites


def proof(timing,publish):
    assert (timing['openings'],timing['span'],timing['gap'])==(14,22,666)
    assert (w.A_GAP,w.carry.GRID,w.carry.WRAP,w.SHIFT,w.FRAME)==(2470,4096,16384,608,640)
    assert x.COSTS==(A,1567,O) and R==w.RX and FRAME==tx.FRAME==640
    ordinary = gate(timing['span'])
    assert ordinary['earliest']==(4940,4096,16384,3168)
    assert ordinary['last']==2994 and ordinary['margin']==174
    # A single positive short residual: 101 clocks to the first counter
    # read, offset >=2, one further tick until the compare flag is visible.
    short = gate(timing['span'],LIGHT,101+64*2+1)
    assert short['last']==2611 and short['margin']==89
    assert sum(short['before'])==sum(ordinary['before'])==timing['openings']-1
    assert short['excluded'] and ordinary['excluded']
    assert not gate(timing['span'],B,230)['excluded']
    distance = separation(timing['gap'],timing['span'])
    assert distance['separated'] and distance['fromWrite']==676
    late = publish['byteDelay']
    span = publish['spanDelay']
    assert windows(1,late)==16 and windows(11,span)==20
    assert bound(18,1,late)==bound(18,11,span)==windows(18)==20
    assert bound(18,12,span)==windows(19)==21
    return dict(regular=ordinary,oneShort=short,separation=distance,
                afterArm=windows(18),afterByte=bound(18,1,late),
                afterSpanThrough11=bound(18,11,span),afterSpanThrough18=bound(18,18,span),
                occupiedUDR=True,ringLimit=18)


def check(root,observer,*paths):
    if not __debug__ or len(paths)!=4:
        raise ValueError('Need active assertions and four images')
    root,observer,*paths = (Path(s).resolve() for s in (root,observer,*paths))
    pair.bind(paths)
    x.anchors(x.job.sense.sources(root))
    for filename,pin in (('UsbSerial.cpp',tx.USB),
            ('HAL.cpp','854d750277444aa849055d4e57768ff2ce4964b34dfe21ecd80cdef3b25601a5'),
            ('PhysicalEClock.h','f447f1b6dc4189d4bbe3efcf36b2c488cd79ae1694802bf4f8d7eab59b9e64f1')):
        tx.w.verify(root/'Repetier'/filename,pin)
    with ProcessPoolExecutor(1) as pool:
        future = pool.submit(pwm,root,observer,paths[0])
        ref,timing,pcs = x.linked(root,paths[0])
        sites = future.result()
    assert len(pcs)==8677 and len(sites)==809
    rows = []
    for index,path in enumerate(paths):
        with ZipFile(path) as archive:
            live.vectors(root,archive)
        img = pair.read(path,index,ref)
        img.code = pair.Instructions(img,ref)
        for pc in pcs|set(sites):
            assert img.code[pc]
        publish = publication(img)
        rows.append((publish,img.code.used))
    assert len(rows)==4 and all(r==rows[0] for r in rows)
    pair.bind(paths)
    return dict(builds=list(pair.ORDER),irqAddresses=len(pcs),pwmAddresses=len(sites),
                distinctAddresses=len(rows[0][1]),timing=timing,publication=publish,
                proof=proof(timing,publish),conditional=True,runHistory=False,
                physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
