"""One-sided exclusion from the last already armed N55 period. See current_cut.md."""
import json
from pathlib import Path
import sys

from .credit_bound import BASE, F, RX, WRITE, earliest
from .windows import profile
from .windows_ack import ACK58, ACK59, TEMP, BUSY

PREVIOUS=144067920
FLAG=144113997
LATE=145966040
CAPACITY=63


def bounds(status):
    # Before publishing ACK59, the ISR must have freed these software slots.
    # Selection to free slot k needs k-2 wire completions already finished.
    retired=max(0,len(ACK58)+status+len(ACK59)-CAPACITY)
    done=max(0,retired-2)
    frames=profile()
    rx=(len(frames[58])+len(frames[59]))*F
    first=len(frames[58])*F+earliest(0)+WRITE
    need=first+done*F if done else 0
    return dict(status=status,retired=retired,finished=done,rx=rx,tx=need,
                excludedFrom=max(PREVIOUS-F+1,FLAG-max(rx,need)))


def pinned(d):
    assert d['start']==LATE
    calls=d['rows']['17']
    w=d['retired'][42][0]
    j,=[i for i,r in enumerate(calls) if r[1]<w<r[-1]]
    assert calls[j-1]==[144066037,144066037,PREVIOUS]
    assert calls[j]==[FLAG,FLAG,144115351] and w==144115194
    assert [r[:4] for r in d['pulses'] if PREVIOUS-2000<=r[0]<=w and r[1]==1 and r[3]]==[
        [144066632,1,False,True],[144114592,1,False,True]]
    assert d['retired'][42][1]==2 and d['retired'][43][1]==1


def measured(d,rx,tx,window,plan):
    s=d['start']
    if s==LATE:
        pinned(d)
    m=window['statusBytes']
    proof=bounds(m)
    # First ACK write and selection, relative to the end of N58.
    index=window['statusIndex']-len(ACK58)
    w=tx['writes'][index]
    sel,=[r[0] for r in tx['services'] if r[4]==w]
    last=window['ack58'][2]
    assert w-sel==WRITE and window['ack58'][6]-s>=11148
    t=sel-last
    assert t>=BASE+RX*((t-1)//F)
    k=proof['retired']
    kth=None
    if k:
        assert k>=3
        wk=tx['writes'][index+k-1]
        kth,=[r[0] for r in tx['services'] if r[4]==wk]
        assert s+proof['tx']<=tx['ends'][index+k-3]<=kth<wk<window['ack59'][4]
    ri=rx['irq'][window['rxIndex']+25][1]
    if s+F>PREVIOUS:
        assert [r for r in d['rows']['17'] if r[1]==plan['selected']][0][0]==FLAG
        if s>=proof['excludedFrom']:
            assert max(kth or 0,ri)>=FLAG and plan['decision']!='pair'
    return dict(**proof,firstTx=sel,requiredTx=kth,lastRx=ri,
                beyondPrefix=s+F>PREVIOUS)


def check(source):
    hal=(source/'Repetier/HAL.cpp').read_text()
    isr=hal.split('ISR(TIMER1_COMPA_vect) {',1)[1].split('} // ISR(TIMER1_COMPA_vect)',1)[0]
    assert isr.index('setMotionTimer(delay, remaining != 0);')<isr.index('sbi(TIMSK1, OCIE1A);')
    head=(source/'Repetier/UsbSerial.h').read_text()
    assert 'transmitBufferSize = 64;' in head and 'transmitCapacity = transmitBufferSize - 1;' in head
    code=Path(__file__).resolve().parents[2].joinpath('joint_start.py').read_text()
    guards=('if not self.flag(7):','if self.mem[0x6f]&2 and (self.sticky or t>=self.t):',
            'elif self.fifo and self.mem[0xc1]&128:', 'elif self.mem[0xc1]&self.mem[0xc0]&32:')
    assert [code.index(x) for x in guards]==sorted(code.index(x) for x in guards)
    assert 'self.tx_empty=max(t,self.tx_end if self.tx_end!=INF else 0)' in code
    assert (len(TEMP),len(BUSY))==(66,18)
    values=[bounds(n) for n in (0,66,84)]
    assert [v['excludedFrom'] for v in values]==[144097357,144097357,144086209]
    for v in values:
        s=v['excludedFrom']
        assert s+F>PREVIOUS
        assert s+max(v['rx'],v['tx'])==FLAG
        assert s-1+max(v['rx'],v['tx'])<FLAG
    return values


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit('Supply firmware f37aed6b and raw late capture')
    pinned(json.loads(Path(sys.argv[2]).read_text()))
    print(json.dumps(check(Path(sys.argv[1])),sort_keys=True))
