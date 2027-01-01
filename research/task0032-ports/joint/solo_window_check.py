"""Audit a lost reply window and a lost forward window on X44 Arduino #3000."""
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import solo_focus_check as focus, solo_focus_sections as sections
from joint import solo_window as run

warm=focus.warm
PINS={'ack':'ef13a046166f1d5db61a60122c0c56b989b38116c6f41d59769a1ac2da8e71b8',
      'gap':'1716fbdef6234b4029a54b340f45706ec630c4616491899d6effc3ab18c709e8'}
# SHA-256 of decoded ACK_RAW in PTY job 164520533550 (lost-buffer, gap-buffer).
AFTER={'ack':'6c0aa3c336d7cd9f6166b33b695024cfd9c443d9c1a2dd490b025595909a1a60',
       'gap':'ebfbabe4462f0695013d4e1a300d0eee4d4e7d441054903387b26ba316d0173a'}
REPLAY='\r\nResend:48\r\nok\r\n'


def responses(d,first):
    """Regenerate answer times from TX interrupts and stores to the ring and UDR."""
    start=first['at']
    raw=d['tx'][first['tx']:].encode('latin1')
    irqs=[r for r in d['rows']['26'] if r[1]>start]
    pubs,ends,_,ctrl,cli,peak=focus.tx.trace(d['txevents'],start,first['tx'],raw,irqs)
    assert ctrl==[r for r in d['controllers'] if r[0]>start]
    assert cli==[r for r in d['temperatures'] if r[0]>start]
    assert ends[-1]<d['states'][-1]['at']
    acks,waits,depths,bare=[],[],[],[]
    pos=0
    for line in raw.splitlines(keepends=True):
        assert line.endswith(b'\r\n')
        end=ends[pos+len(line)-1]
        if line.startswith(b'ok '):
            acks.append([int(line[3:]),end])
        elif line==b'ok\r\n':
            bare.append(end)
        elif line==b'wait\r\n':
            waits.append(end)
            depths.append(pubs[pos][1])
        pos+=len(line)
    gap=d['focus']=='gap'
    assert acks==d['acks'] and waits==d['waits'] and depths==[5 if gap else 9,0]
    assert bare==d['resync'][:1] and len(bare)==int(gap)
    assert raw.count(REPLAY.encode())==int(gap)
    if gap:
        assert b'ok 47\r\nwait\r\nwait\r\n'+REPLAY.encode()+b'ok 48\r\n' in raw
    else:
        assert b'wait\r\nwait\r\nok 54\r\n' in raw
    clean=dict(d,tx=d['tx'].replace(REPLAY,'',1))
    stats=warm.reports(clean,first)
    assert stats['wait']==2 and stats['busy']==stats['reports']==3
    return dict(**stats,waitDepth=depths,peakTx=peak)


def expand(d,start):
    """Include the rejected window and the sync bytes in the actual RX stream."""
    name=d['focus']
    gap=name=='gap'
    frames=run.commands(name)
    earlier=b''.join(frames[33:39])
    later=b''.join(frames[39:45])
    assert sha256(earlier).hexdigest()=='abd732075792a2d7ef758ddafb785729ab334478f62f684501697252944d6ced'
    assert sha256(later).hexdigest()==AFTER[name]
    assert frames[-1]==warm.SHUTDOWN
    assert [n for n,_ in d['acks']]==list(range(15,233))
    assert len(d['packets'])==len(frames)==218 and sum(map(len,frames))==3980
    at=start+10000
    wire=[]
    def add(data):
        nonlocal at
        for b in data:
            at+=640
            wire.append([at,b])
    for n,frame in enumerate(frames,15):
        if n==48:
            assert at<=d['acks'][32][1]
            if gap:
                at=d['waits'][1]+640
                assert d['rejected']==[at,at+len(later)*640]
                add(later)
                bare,sync,done=d['resync']
                assert d['rejected'][0]+7*640<bare<at<sync==bare+17*16000
                at=sync
                add(bytes(64))
                assert done==at+19*640
            else:
                assert d['rejected']==d['resync']==[]
                at=d['acks'][32][1]+640
        elif n==49 and gap:
            at=d['acks'][33][1]+640
        elif n==54 and not gap:
            assert at<d['waits'][0]
            at=d['waits'][1]+640
        elif 20<=n<=47 or n>=(54 if gap else 60):
            at=max(at,d['acks'][n-20][1]+640)
        begin=at
        add(frame)
        assert d['packets'][n-15]==[n,begin,at] and at<d['acks'][n-15][1]
    return wire


def wire(d,first):
    assert [s for _,s in d['sender']]==warm.PREFIX
    assert [t for t,_ in d['sender']]==[s['at']+10000 for s in d['states'][:4:2]]
    prefix=[[t+640*i,v] for t,s in d['sender'] for i,v in enumerate(s.encode())]
    data=expand(d,first['at'])
    age=warm.bed.audit_wire(d,prefix+data)
    reads=d['reads'][len(prefix):]
    assert len(reads)==(4142 if d['focus']=='gap' else 3980)
    return reads,dict(wireBytes=len(data),wholeMaxRx=age,jobMaxRx=max(t-u for u,t,_ in reads))


def outage(d,first):
    """Was any usable successor present at the only intermediate drain?"""
    gap=d['focus']=='gap'
    job=dict(d,case='mesh',pulses=[p for p in d['pulses'] if p[0]>first['at']],
             checkpoints=d['checkpoints'][:-1])
    corners=warm.layers.xyz.check(job)
    counts,lag=sections.layers(d,corners)
    assert counts==[[64,11],[63,11],[69,15] if gap else [67,13],[64,11]]+[[64,11],[63,11]]*6
    row,=[r for r in d['retired'][:-1] if r[1]==0]
    empty=row[0]
    assert corners[7][0]<empty<corners[11][0]
    index=40 if gap else 46   # first dispatch after the silence, including setup
    next_bit=d['waits'][1]+640
    assert d['commands'][index-1]<d['waits'][0]<empty<d['waits'][1]<next_bit
    assert not any(d['waits'][0]<t<=next_bit for _,t,_ in d['reads'])
    assert not any(empty<t<=next_bit for t,*_ in d['pulses'])
    assert [(t-empty,k) for t,k,hi,_ in d['extruder'] if hi and empty<t<=next_bit]==[
        (353 if gap else 352,-1)]
    # In gap the original high frames provoke a request, never a dispatch.
    assert next_bit==(d['rejected'][0] if gap else d['packets'][39][1])
    good=d['packets'][index-7]
    assert good[0]==(48 if gap else 54) and next_bit<=good[1]<good[2]<d['commands'][index]
    return dict(emptyAt=empty,untilFirstBit=next_bit-empty,untilAcceptedFrameEnd=good[2]-empty,
                layerThree=counts[2],lastE=lag)


def check(d):
    first=warm.common(d)
    replies=responses(d,first)
    reads,rx=wire(d,first)
    stats=dict(**replies,**rx,**outage(d,first),**warm.motion(d,first['at']),
               **focus.heating(d,first,reads))
    assert stats['drains']==1 and stats['extrusion']['endDifference']==0
    assert not any(d['states'][-1][k] for k in ('queued','lines','e'))
    return stats


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=2:
        raise SystemExit('Supply the trace directory with assertions enabled')
    for name,pin in PINS.items():
        raw=(Path(sys.argv[1])/name).read_bytes()
        assert sha256(raw).hexdigest()==pin
        data=json.loads(raw)
        assert data['focus']==name
        print(name,json.dumps(check(data),sort_keys=True))
