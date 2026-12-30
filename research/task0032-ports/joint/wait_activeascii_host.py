"""X44 #2995. Initial ASCII scheduling and the first V2 grant in Stream."""
from contextlib import redirect_stdout
from hashlib import sha256
import inspect
from io import StringIO
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_actual as actual, wait_activecredit as credit
from solo_endpoint_pause import Pause

binary = credit.binary
Route = binary.solo_route.Route
Trial = binary.solo_route.start.Trial
FIRST_GAP = 250641
PEAK = 122
RESET = b'N14 M110*22\n'
PIN = 'ae986b2119e9a166c7f3429be3a51116ce569e37b6c72a01667217424730a171'


def methods():
    classes = binary.Stream,binary.Print,Route,Trial,Pause
    rows = [cls.__dict__[k] for cls in classes for k in
            ('__init__','read','write','queue','send','snapshot','boundary') if k in cls.__dict__]
    assert sha256('\n'.join(map(inspect.getsource,rows)).encode()).hexdigest()==PIN


def host():
    # Keep the host classes and counters. Omit boot and peripheral actions.
    with patch.object(Route,'__init__',lambda cpu,*args:setattr(cpu,'rows',{})):
        h = binary.Stream(None,None,None)
    h.idx,h.moment,h.old,h.dms = 0,0,0,0
    h.at_loop,h.tag = 0x36304,0x341e8
    h.started,h.skip = False,False
    h.output,h.mem,h.trace = bytearray(),bytearray(0x2200),{}
    h.host,h.fifo,h.commands,h.sender,h.states,h.pulses = [],[],[],[],[],[]
    h.mode,h.xyz = 'blank',[0,0,0]
    assert h.next_disp==[1,7,266]
    return h


def visit(h,t,dispatch=False):
    h.cy = t
    with patch.object(Trial,'boundary',lambda cpu,pc:False),redirect_stdout(StringIO()):
        h.boundary(h.tag if dispatch else h.at_loop)


def ascii_batch(h,at):
    visit(h,at)
    data = h.batches[h.idx-1]
    assert h.sender[-1]==(at+10000,data.decode())
    assert h.host==[(at+10000+i*640,v) for i,v in enumerate(data)]
    last = h.host[-1][0]
    h.host.clear()
    return last


def before_reset():
    h = host()
    t = ascii_batch(h,1)
    visit(h,t,True)
    visit(h,t)
    visit(h,t+240000)
    assert h.idx==1 and h.moment==t
    last = ascii_batch(h,t+240001)
    for i in range(6):
        visit(h,last-6+i,True)
    assert h.idx==2 and len(h.commands)==7 and not h.moment
    assert last-h.states[-1]['at']==50320 and h.batches[1][52:]==RESET
    return h,last


def exercise():
    h,last = before_reset()
    # Host-side lower envelope only. Do not synthesize a reply or assume
    # that the firmware can free the FIFO on the very cycle of the last LF.
    visit(h,last)
    visit(h,last+240000)
    assert h.moment==last and not h.sent
    visit(h,last+240001)
    assert not h.acked and not h.output
    assert h.sent==[(15+k,last+250001+14080*k,last+250001+14080*(k+1)) for k in range(5)]
    assert h.host==[(last+FIRST_GAP+i*640,b) for i,b in enumerate(b''.join(h.packets[:5]))]
    pre,packets = credit.parse.loss.profile()
    assert pre==b''.join(h.batches[:2]) and packets==h.packets
    assert list(map(len,h.batches[:2]))==[4,64] and pre.splitlines(keepends=True)[7:]==[RESET]
    assert len(RESET)+len(h.host)==PEAK and PEAK<=127
    return dict(asciiBytes=len(pre),n14=len(RESET),granted=len(h.sent),ackRequired=False,
                firstGap=h.host[0][0]-last,peak=PEAK)


def trace(d,events,batches):
    states = d['states'][:5]
    assert [s['commands'] for s in states]==[0,1,1,7,7]
    s0,m1,s1,m,c = [s['at'] for s in states]
    assert s1-m1>240000 and c-m>240000
    assert d['sender']==[[s+10000,b.decode()] for s,b in zip((s0,s1),batches,strict=True)]
    wire = [[first+640*i,b] for first,body in d['sender'] for i,b in enumerate(body.encode())]
    assert len(wire)==68 and d['received'][:68]==wire
    assert all([a,v]==wire[i] and a<t<=(m1 if i<4 else m) for i,(a,t,v) in enumerate(d['reads'][:68]))
    first,lf = c+10640,wire[-1][0]
    assert d['packets'][:5]==[[15+k,c+10000+k*14080,c+10000+(k+1)*14080] for k in range(5)]
    assert d['received'][68:178]==[[first+640*i,v] for i,v in enumerate(b''.join(binary.packets()[:5]))]
    assert first-lf>=FIRST_GAP and d['commands'][6]<=m
    raw = d['tx'].encode('latin1')
    _,sent = actual.ring(raw,events)
    end = raw.index(b'ok 15\r\n')
    assert raw[end-4:end]==b'ok\r\n' and states[4]['tx']==end
    return [lf,m,sent[end-1][1],c,c+10000,first]


def run(root):
    if not __debug__:
        raise ValueError('Enable assertions')
    methods()
    result = exercise()
    rows = []
    for ms,(pin,obs) in actual.PINS.items():
        d = actual.load(root/f'pause-{ms}.json',pin)
        events = actual.load(root/f'pause-{ms}.obs',obs)
        assert d['ms']==ms
        rows.append(trace(d,events,host().batches[:2]))
    assert rows==[[114679215,120232375,120241440,120474342,120484342,120484982]]*4
    return dict(host=result,observed=rows[0],runs=len(rows),conditional=True,
                physicalAcceptance=False,serverProof=False,releaseProof=False)


if __name__=='__main__':
    print('WAIT_ACTIVEASCII_HOST',json.dumps(run(Path(sys.argv[1])),sort_keys=True))
