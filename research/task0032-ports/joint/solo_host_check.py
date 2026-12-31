"""Audit X44 port travel, ACK ordering and receiver data on the V1 server contours."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import solo_host_frames as frames,solo_layers as layers,solo_credit as credit

START=layers.xyz.START


def arrivals(mode,packets,acks,retry):
    """Expand credited originals and the one possible retransmission onto the wire."""
    limit,expected=frames.make(mode)
    if (mode=='resend')!=bool(retry):
        raise ValueError('Missing or spurious retry')
    return expand(START,limit,expected,packets,acks,retry,48 if retry else None)


def expand(start,limit,expected,packets,acks,retry,bad,delay=0):
    """Model the wire from the numbered ACKs. Only N58 can have an extra hold."""
    if bool(retry)!=(bad is not None) or (retry and (limit!=5 or bad not in (48,91))):
        raise ValueError('Wrong retry profile')
    if delay<0:
        raise ValueError('Negative hold')
    stats=credit.window(packets,acks)
    if stats['maxFrames']!=limit or stats['maxBytes']!=19*limit:
        raise ValueError('Different send window')
    wire=[]
    at=start+10000
    def add(data):
        nonlocal at
        for b in data:
            at+=640
            wire.append([at,b])
    for i,((n,begin,end),frame) in enumerate(zip(packets,expected,strict=True)):
        if i>=limit:
            at=max(at,acks[i-limit][1]+640)
        if n==58:
            at+=delay
        if begin!=at:
            raise ValueError('Frame started at wrong credit',n)
        if n==bad:
            frame=frame[:-1]+bytes([frame[-1]^1])
        add(frame)
        if end!=at:
            raise ValueError('Frame length',n)
        if bad is not None and n==bad+4:
            first=bad-15
            ack,send,done=retry
            if not acks[first-1][1]<ack<acks[first][1] or send!=max(at,ack+17*16000):
                raise ValueError('Unexpected recovery time')
            at=send
            add(bytes(64))
            for j in range(first,first+5):
                add(expected[j])
                if at>=acks[j][1]:
                    raise ValueError('ACK before restored line',15+j)
            if at!=done:
                raise ValueError('Incomplete retry')
    return wire,stats


def responses(text,mode):
    if not text.endswith('\r\n') or text!=''.join(s+'\r\n' for s in text.splitlines()):
        raise ValueError('Bad serial line ending')
    lines=text.splitlines()
    acks=[s for s in lines if s.startswith('ok ')]
    if acks!=[f'ok {n}' for n in range(15,232)]:
        raise ValueError('Missing or repeated ACK')
    control=[s for s in lines if s.startswith(('Error','Resend','Skip')) or s=='ok']
    if mode=='resend':
        i=lines.index('ok 47')
        recovery=['Error:Wrong checksum','','Resend:48','ok']
        if lines[i+1:i+6]!=recovery+['ok 48'] or control!=[s for s in recovery if s]:
            raise ValueError('Different recovery sequence',lines[i:i+7])
    elif control:
        raise ValueError('Unexpected response',control)
    if [s for s in lines if s.startswith('X:')]!=['X:9.40 Y:0.00 Z:0.20 E:0.00',
                                                 'X:33.17 Y:1.27 Z:2.00 E:3.00']:
        raise ValueError('Unexpected M114')
    if (lines[:2]!=['ok 15','X:9.40 Y:0.00 Z:0.20 E:0.00'] or
            lines[-5:]!=['ok 229','ok 230','X:33.17 Y:1.27 Z:2.00 E:3.00','ok 231','TargetExtr0:0']):
        raise ValueError('Missing shutdown reply')
    polls=frames.MODES[mode][1]
    temperatures=[(lines[i-1],s) for i,s in enumerate(lines) if s.startswith('T:')]
    expected=[(f'ok {15+n+i}','T:190.0 /210 @:250 B:23.0 /0 B@:0 C:24.2 /0 C@:0  F:0 /20 @:0')
              for i,n in enumerate(polls,1) if i>1]
    if temperatures!=expected:
        raise ValueError('Unexpected temperature reports')
    return dict(polls=len(polls),reports=len(temperatures),
                busy=lines.count('busy: processing'),wait=lines.count('wait'))


def check(data):
    mode=data['case']
    wire,stats=arrivals(mode,data['packets'],data['acks'],data.get('retry'))
    first,=(s for s in data['states'] if s['at']==START)
    final=data['states'][-1]
    if (first['commands']!=7 or final['commands']!=224 or final['loss'] or final['terminal']
            or final['e'] or final['tx']!=len(data['tx']) or final['at']<data['acks'][-1][1]):
        raise ValueError('Invalid completion')
    if data['received'][68:]!=wire or len(data['reads'])!=len(wire)+68:
        raise ValueError('Different input')
    prev=START
    age=0
    for (t,b),(u,at,v) in zip(wire,data['reads'][68:],strict=True):
        if (t,b)!=(u,v) or not prev<at or not 33<=at-t<1280:
            raise ValueError('Wrong, late or unordered RX',t,at)
        age=max(age,at-t)
        prev=at
    replies=responses(data['tx'][first['tx']:],mode)
    corners=layers.xyz.check(dict(data,case='mesh'))
    supply=layers.supply(dict(data,case='mesh'))
    if data['depth']!=40:
        raise ValueError('Expected full queue')
    e=layers.flow.check(data,corners)
    if e['net']!=842:
        raise ValueError('Different ECMP',e)
    return dict(**stats,wire=len(wire),maxRx=age,**replies,peak=data['depth'],
                **supply,
                duration=layers.elapsed(data['retired'],corners),extrusion=e,endXYZ=final['xyz'])


if __name__=='__main__':
    folder,=sys.argv[1:]
    if not __debug__:
        raise ValueError('Assertions required')
    results={}
    for mode in frames.MODES:
        raw=json.loads((Path(folder)/mode).read_bytes())
        assert mode==raw['case']
        results[mode]=check(raw)
    print('SOLO_HOST_CHECK',json.dumps(results,sort_keys=True))
