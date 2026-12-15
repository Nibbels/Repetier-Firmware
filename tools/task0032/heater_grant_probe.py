#!/usr/bin/env python3
"""Isolated heater-grant instruction counts from verified-build archives.

Uses the repository's linked AVR interpreter, fixed TCNT3/5 and W1C flags.
Counts each masked interval after CLI through restoration of SREG. No IRQ
dispatch, ticking timers, ongoing conversions, IO model or global WCET claim.
The result is a separate control for coincident RX/IRQ phase measurements.
"""
import argparse
from hashlib import sha256
import itertools
import json
from pathlib import Path
import re
import sys
import zipfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'avr-motion-diagnostics'))
from linked_motion import CPU, Image

BOARDS=('RF1000','RF2000','RF2000v2','RF2000-X44')
TICKET=0x1b00
TIFR3, TIMSK3, TCNT3, OCR3A=0x38, 0x71, 0x94, 0x98
TIFR5, TCNT5, OCR5A=0x3a, 0x124, 0x128
VALID, FRESH, BUSY, RESERVED, MATCH, PREVIOUS=1,2,4,8,16,32


class GrantCPU(CPU):
    def __init__(self,img):
        super().__init__(img)
        self.w1c=[]
        self.transitions=[]

    def write(self,addr,value):
        if addr in (TIFR3,TIFR5):
            self.w1c.append((addr,value))
            self.mem[addr]&=255^value
        else:
            super().write(addr,value)

    def irqchange(self,old):
        super().irqchange(old)
        self.transitions.append((self.cy,self.flag(7)))


def symbol(img,key):
    pattern=r'(?:(?:_ZN12_GLOBAL__N_1'+str(len(key))+key+r'E(?:\.lto_priv\.[0-9]+)?)|\(anonymous namespace\)::'+key+r')'
    name,=(n for n in img.symbols if re.fullmatch(pattern,n))
    return img.addr(name),img.sizes[name]


def check(img):
    channels=3 if img.board in ('RF2000','RF2000v2') else 2
    full=(1<<channels)-1
    entry=img.find('HAL::setHeaterDuty(')
    duty,size=symbol(img,'requestedDuty')
    assert size==channels+2 and img.addr('_end')<=TICKET
    state,count=symbol(img,'heaterSampleState')
    assert channels<=count<=channels+1
    progress,_=symbol(img,'heaterGrantProgress')
    failed,_=symbol(img,'heaterLeaseFailed')
    enable=[symbol(img,s)[0] for s in ('watchdogActive','outputsAdmitted','heaterLeaseReady')]
    cookie=img.addr('heaterResetCookie')
    rows=[]
    for channel,active,wrap,age,newer in itertools.product(
            range(channels),range(full+1),(False,True),(56,6250,6251),(False,True)):
        c=GrantCPU(img)
        c.sreg=128
        # AVR ABI. An interior reserved sample, or the same ticket with a
        # newer interior publication. The destructor has not yet run.
        c.r[24]=channel
        c.r[22]=230
        c.setpair(20,TICKET)
        c.put(TICKET,channel)
        now=50 if wrap else 7000
        c.put(TICKET+1,now-age,2)
        c.put(TCNT3,now,2)
        c.put(TCNT5,1000,2)
        c.put(OCR5A,9000,2)
        for addr in enable:
            c.put(addr,1)
        for i in range(channels):
            c.put(duty+i,255 if active&(1<<i) else 0)
            c.put(OCR3A+2*i,now+5000,2)
            c.put(state+i,VALID)
        c.put(state+channel,VALID|FRESH|BUSY|RESERVED|(0 if newer else MATCH))
        bit=1<<channel
        c.put(TIMSK3,active<<1)
        stale=(full^active)<<1
        c.put(TIFR3,stale|int(wrap))
        c.run(entry)
        # One witnessed wrap is allowed. No powered witness conservatively
        # retires the reservation. Age 6251 must consume even on rejection.
        live=not wrap or bool(active)
        grant=live and age<=6250
        expected=BUSY
        if live:
            expected|=VALID|(FRESH if newer else 0)|(PREVIOUS if wrap else 0)
        assert c.get(state+channel)==expected
        assert c.get(progress)==(bit if grant else 0) and not c.get(failed)
        assert c.get(cookie,4)==(0xd39a6c51 if grant else 0)
        assert c.get(TIMSK3)==(active|(bit if grant else 0))<<1
        writes=[(TIFR3,1)] if wrap else []
        if grant and not active&bit:
            writes.append((TIFR3,bit<<1))
        assert c.w1c==writes and c.get(TIFR3)==(stale&~(bit<<1) if grant else stale)
        for i in range(channels):
            renewed=grant and i==channel
            assert c.get(duty+i)==(230 if renewed else 255 if active&(1<<i) else 0)
            assert c.get(OCR3A+2*i,2)==now+(12500 if renewed else 5000)
        assert c.minsp>TICKET+2 and [v for _,v in c.transitions]==[0,1] and c.flag(7)
        assert c.maxirq==c.transitions[1][0]-c.transitions[0][0]
        rows.append(dict(channel=channel,active=active,wrap=wrap,age=age,newer=newer,
                         granted=grant,masked=c.maxirq,total=c.cy))
    def sample(mask,wrap=False):
        return [r['masked'] for r in rows if r['active']==mask and r['wrap']==wrap
                and r['age']==56 and not r['newer']]
    return dict(setter=hex(entry),cases=len(rows),grants=sum(r['granted'] for r in rows),
                ch0Only=sample(1)[0],allActive=sample(full),allActiveWrap=sample(full,True),
                maximumCase=max(rows,key=lambda r:r['masked'])),rows


def run(path,boards,details=False):
    result=dict(archiveSha256=sha256(path.read_bytes()).hexdigest(),boards={})
    with zipfile.ZipFile(path) as z:
        info=json.loads(z.read('summary.json'))
        assert not info['failures']
        result['testedSha']=info['sha']
        for board in boards:
            target=info['targets'][board]
            elf=target['elf_sha256']
            for name,digest in (('Repetier.ino.elf',elf),('Repetier.ino.hex',target['image_sha256']['Repetier.ino.hex'])):
                assert sha256(z.read(board+'/build/'+name)).hexdigest()==digest
            report,rows=check(Image(path,board))
            result['boards'][board]=dict(report,elf=elf)
            if details:
                result['boards'][board]['rows']=rows
    return result


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archives',nargs='+',type=Path)
    parser.add_argument('--board',choices=BOARDS,action='append')
    parser.add_argument('--details',action='store_true')
    args=parser.parse_args()
    for path in args.archives:
        print(json.dumps(run(path,args.board or BOARDS,args.details)),flush=True)
