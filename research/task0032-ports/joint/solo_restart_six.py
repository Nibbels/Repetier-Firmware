"""X44 #3000. Distinguish a short receive tail from a continuous resend exchange."""
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import solo_window_check as window, solo_focus_tx as uart, solo_restart_gate as gate

FRAME = gate.FRAME
TX = max(gate.wait_powered.GAPS)


def shift(writes):
    """First shift start, least spare until underrun, and phase of the next RX."""
    if len(writes)<2 or any(type(t) is not int or t<0 for t in writes):
        raise ValueError('Need a timestamp for each UDR store from an idle sender')
    first = writes[0]
    slack = []
    for i,t in enumerate(writes[1:],1):
        gap = first+i*FRAME-t
        if not 0<gap<FRAME:
            raise ValueError('Underrun, endpoint tie or UDR still occupied')
        slack.append(gap)
    return first,min(slack),(-first)%FRAME


def phase_band(x):
    """Inclusive shifts around the reference for which even an 84-cycle TX is clear."""
    if type(x) is not int or not TX<x<FRAME:
        raise ValueError('The reference phase already admits a tie or overlap')
    return x-FRAME+1,x-TX-1


def ack(d,start,raw,pubs,ends):
    # The sender returns to five outstanding numbers. N60 needs ACK55, not ACK54.
    last = d['packets'][44][2]-start
    i = raw.index(b'ok 55\r\n')
    assert raw[i-18:i]==b'busy: processing\r\n'
    assert raw[i-20:i-18]==b'\r\n' and raw[raw.index(b'ok 54\r\n')+7:i-18].startswith(b'T:')
    lf,busy,head,end = pubs[i-19][0],pubs[i-18][0],pubs[i][0],ends[i+6]
    assert [t-start for t in (lf,busy,head,end)]==[56179,68003,88229,92762]
    assert d['packets'][45][:2]==[60,end+FRAME]
    assert last==86*FRAME and start+last<lf<busy<head
    assert gate.required(9770)==7169
    return dict(last=last,tailGateFrom=last-9770,temperatureLFHead=lf-start,ack55Head=head-start)


def gap(d,start,raw,pubs,ends):
    # Bound to the first, rejected copy only. N54 is an M105, never executed here.
    assert d['rejected']==[start,start+98*FRAME]
    i = raw.index(window.REPLAY.encode())
    head = pubs[i][0]
    assert len(window.REPLAY)==17 and set(pubs[i:i+17])=={(head,0,40)}
    assert ends[i-1]==start-FRAME and head-start==18099
    writes = [(t-start,v) for t,_,a,v,*_ in d['txevents']
              if start<t<d['rejected'][1] and a==uart.DATA]
    assert bytes(v for _,v in writes)==window.REPLAY.encode()
    first,spare,x = shift([t for t,_ in writes])
    assert (first,spare,x)==(18152,350,408)
    assert ends[i:i+17]==[start+first+k*FRAME for k in range(1,18)]
    assert ends[i+16]==d['resync'][0]<d['rejected'][1]<d['resync'][1]
    incoming = [t-start for t,_ in d['received'] if start<t<=d['rejected'][1]]
    assert incoming==list(range(FRAME,99*FRAME,FRAME))
    left = sum(t>=head-start for t in incoming)
    assert left==70 and TX==84<x
    # Include the last, empty interrupt. The first store launches the
    # initially idle shifter, so only the subsequent choices use its grid.
    choices = [(t-start,e-t) for _,t,e in d['rows']['26'] if start<t<d['rejected'][1]]
    assert [duration for _,duration in choices]==[78]*12+[84]+[74]*4+[61]
    assert [t+42 for t,_ in choices[:-1]]==[t for t,_ in writes]
    delays = [t-first-i*FRAME for i,(t,_) in enumerate(choices[1:])]
    assert (min(delays),max(delays))==(0,248)
    assert min((-t)%FRAME for t,_ in choices)==160
    return dict(last=incoming[-1],leftAtReply=left,firstStore=first,spare=spare,
                nextRx=x,phaseChange=phase_band(x))


def check(root,name):
    blob = (root/name).read_bytes()
    assert sha256(blob).hexdigest()==window.PINS[name]
    d = json.loads(blob)
    assert d['focus']==name
    window.check(d)
    row, = (r for r in d['retired'][:-1] if r[1]==0)
    # 0x46a and 0x46e are target and applied compensation. The actual
    # and nominal motor positions at 0x45e and 0x462 are different.
    assert row[6:]==[-1,0,561,563,0,-2,-2]
    start = d['waits'][1]+FRAME
    move = d['commands'][48 if name=='ack' else 40]
    assert row[0]<start<move
    assert not any(start<=t<move for t,_ in d['controllers'])
    assert not any(row[0]<t<move for key in ('book','pulses') for t,*_ in d[key])
    service = [(t,e) for _,t,e in d['rows']['21'] if row[0]<t<move]
    assert [e-t for t,e in service]==[231,145] and service[-1][1]<start
    assert [(t-row[0],sign) for t,sign,hi,_ in d['extruder'] if row[0]<t<move and hi]==[
        (352 if name=='ack' else 353,-1)]
    assert {(q,en) for t,*_,q,en,_ in d['txevents'] if start<=t<move}=={(0,5)}
    ref = d['states'][4]
    raw = d['tx'][ref['tx']:].encode('latin1')
    pubs,ends,*_ = uart.trace(d['txevents'],ref['at'],ref['tx'],raw,
                              [r for r in d['rows']['26'] if r[1]>ref['at']])
    case = ack if name=='ack' else gap
    return dict(wire=start,move=move-start,**case(d,start,raw,pubs,ends))


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=2:
        raise SystemExit('Supply the trace directory with assertions enabled')
    runs = {name:check(Path(sys.argv[1]),name) for name in ('ack','gap')}
    print(json.dumps(dict(**runs,conditional=True,releaseProof=False),sort_keys=True))
