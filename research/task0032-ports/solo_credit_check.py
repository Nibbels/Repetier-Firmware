"""Reconcile raw RX head and tail, complete wire and outstanding command count."""
from bisect import bisect_right
from collections import Counter
import json
from hashlib import sha256
from solo_gain_check import PINS
from pathlib import Path
import struct
import sys
import solo_endpoint_print_check as check


def audit(d, credit, ms):
    assert credit in (1,2,5) and ms==d['ms']
    assert d['mode']=='binary' and len(d['commands'])==266 and d['finalE']==896
    assert not d['states'][-1]['loss']
    assert not any(w in d['tx'] for w in ('Skip','Resend','Error:'))
    binary=d['packets']
    assert len(binary)==len(d['acknowledgements'])==259
    wire = [[t+i*640,v] for t,s in d['sender'] for i,v in enumerate(s.encode())]
    assert len(wire)==68
    text_end=len(wire)
    ready = binary[0][1]
    ack=d['acknowledgements']
    for i, ((n,t,end),(a,done)) in enumerate(zip(binary,ack,strict=True)):
        assert a==n==i+15 and t<end<done and d['tx'].count(f'ok {n}\r\n')==1
        if i>=credit:
            ready=max(ready,ack[i-credit][1]+640)
        assert ready+(ms*16000 if n==238 else 0)==t
        if n==238:
            assert d['before']==ready
        if n<=270:
            body=struct.pack('<HHHHfff',4557,0,n,1,(n-14)/5,(n-14)/80,5880)
        elif n<273:
            body=struct.pack('<HHHH',4227,0,n,400 if n==271 else 114)
        else:
            body=struct.pack('<HHHHi',5251,0,273,104,0)
        data = body+bytes([sum(body)%255,sum((len(body)-j)*b for j,b in enumerate(body))%255])
        assert end==t+640*len(data)
        wire.extend([t+(j+1)*640,v] for j,v in enumerate(data))
        ready=end
    assert len(wire)==5734
    check.base.audit_wire(d,wire)
    if credit==5:
        check.wire(d,True,pause=ms*16000)
    # A planner entry on a foreground CPU occurs outside all USART0_RX
    # interrupts. At that point every serviced byte has reached the ring.
    delivered=[end for _,_,end in d['rows']['25']]
    rx={}
    for i,(t,n,idx,q,actual,rate,count,start) in enumerate(d['rateTrace']['pre']):
        assert n==i+15
        read=bisect_right(delivered,t)
        consumed=text_end+22*(i+1)
        size=read-consumed
        assert 0<=size<=credit*22
        if 'rxSize' in d:
            when,head,tail=d['rxSize'][i]
            assert d['credit']==credit and t==when
            assert size==(head-tail)%256 and head==read%256 and tail==consumed%256
        rx[n]=(size,q,rate,count)
    assert len(rx)==256 and all(rx[n][0]==22*min(credit,237-n) if ms else rx[n][0]==22*credit
                                for n in range(233,238))
    # X9.4 to X0.2 is a reversal. Counts after that are strictly positive.
    events=[(t,sign) for t,axis,sign,rise,*_ in d['pulses']
            if t>binary[0][1] and axis==0 and rise]
    def pos(n):
        return (7619*(n-14)+125)//250
    first=1432-pos(15)
    cut=first+pos(237)-pos(15)
    assert (first,cut)==(1402,8168)
    assert [int(v) for _,v in events]==[0]*first+[1]*(pos(270)-pos(15))
    gap=events[cut][0]-events[cut-1][0]
    drains=[t for t,_,q,*_ in d['depths'] if not q]
    assert drains and len(drains)<=2
    if len(drains)==2:
        assert events[cut-1][0]<drains[0]<events[cut][0]
    gaps=[]
    for n in range(237,240):
        k=first+pos(n)-pos(15)
        gaps.append(events[k][0]-events[k-1][0])
    assert gaps[0]==gap
    print('gaps',gaps,'drains',len(drains)-1,'actual queue at N238..240',
          [row[4] for row in d['rateTrace']['pre'][223:226]])
    zone=[n for n in range(15,233) if rx[n][1]>=32 and rx[n][2] and rx[n][3]]
    sizes=Counter(rx[n][0] for n in zone)
    print('window',credit,'ms',ms,'deep profile',len(zone),sorted(sizes.items()),
          'N233..238', [rx[n][0] for n in range(233,239)],
          'queue', [rx[n][1] for n in range(233,239)],
          'rate', [rx[n][2] for n in range(233,239)])
    return rx


def main():
    if not __debug__ or len(sys.argv) not in (2,3):
        raise SystemExit('Supply observer directory and optionally the five-credit gain directory')
    path=Path(sys.argv[1])
    digest=sha256()
    for credit in (1,2,5):
        root=path if credit==5 else path/f'credit{credit}'
        for ms in (0,200,275,500):
            name=f'pause{ms}.json' if ms else 'wet.json'
            raw=(root/name).read_bytes()
            digest.update(sha256(raw).digest())
            d=json.loads(raw)
            assert len(d['rxSize'])==256
            assert d['credit']==credit
            audit(d,credit,ms)
            if credit==5 and len(sys.argv)==3:
                reference=(Path(sys.argv[2])/name).read_bytes()
                assert sha256(reference).hexdigest()==PINS[name]
                ref=json.loads(reference)
                for k,v in d.items():
                    if k not in ('rxSize','credit'):
                        assert v==ref[k], k
    assert digest.hexdigest()=='6f0cc7e464bd5fcc39f1ab499c8f85d41c5106843d4b5ae78705ce9ae677743b'
    print('12 streams, releaseProof=False')


if __name__=='__main__':
    main()
