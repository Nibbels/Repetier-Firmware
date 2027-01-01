"""X44 #2995 and #3000. Last opposing E step at a settled M400 poll."""
from bisect import bisect_left
from hashlib import file_digest,sha256
from itertools import product
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from advance import release

hand,interval = release.hand,release.interval
M400,AFTER,CLI,PUMP,AGAIN = 0xb346,0xb352,0x9fe0,0xa038,0xa03c
PINS = ('c439f282cf8f7e8fe5c877e8691affd7e42268896bce2f65d9e1f152efee4b61',
        'a8c159c328c84489b84590159efcedd30d77278b408c08a12cb7cafd3b853f6a')


def poll(c,first,blocked=False):
    """Keep waitForMotion's real frame. Skip the periodic function's body."""
    before = c.state()
    if first:
        c.execute(M400,stop=(PUMP,AFTER))
    else:
        assert c.flag(7) and c.get(0x4b8)==1
        c.trace,c.events,c.samples = [],[],[]
        c.cy,c.stop = 0,{PUMP,AFTER}
        try:
            c.run(AGAIN,6000)
        except hand.Exit:
            pass
    assert c.flag(7)
    at = {pc:t for pc,t,_ in c.trace}
    assert at[CLI]==(83 if first else 31)
    p,h,relax,w,d,_,mask = before
    assert not h and not any(a==0x22 for _,a,_,_ in c.events)
    if blocked:
        assert interval.DRAIN not in at and c.state()==before
    else:
        assert at[interval.DRAIN]-at[CLI] in (89,91)
        assert c.state()==(p,0,relax,w if mask==7 else 0,d,int(bool(p)),7)
        if mask==7:
            # Even a poll between DIR and STEP must not advance or postpone the edge.
            assert not c.samples and not any(a in (0x35,0x47,0x6e) for _,a,_,_ in c.events)
    assert c.trace[-1][0]==(PUMP if p else AFTER)
    assert c.get(0x4b8)==int(bool(p))
    if not p:
        assert c.r[24]==1


def chain(img,sign,blocked,armed,rest):
    c = hand.Cpu(img,q=sign,direction=-sign,armed=armed)
    c.put(hand.E+5,40,4)
    c.put(hand.E+9,rest,4)
    c.put(0x673,4)
    c.put(0x26,64)
    c.put(0x100,2)
    if blocked:
        c.put(blocked,1)  # Nonempty queue or +1 Z correction. Neither grants drain.
        poll(c,True,True)
        c.put(blocked,0)
    poll(c,not blocked)
    calls = 0
    while c.state()[0]:
        assert calls<3
        poll(c,False)
        pulse = interval.compare(c,40)
        calls += 1
        assert pulse in (0,sign)
    assert calls==2+int(armed and rest>0) and pulse==sign
    poll(c,False)
    assert not interval.compare(c,40) and c.state()[-1]==5
    return calls


def prefix(f):
    """First fixed point. Work from joint/wait_column, warm B up to 850."""
    t = f
    while t<100000:
        nxt = (f+(2+t//3001)*1046+2*262+(2+t//4096)*850+(2+t//16384)*85
               +(4+t//640)*82+(3+t//640)*74)
        if nxt==t:
            return t
        t = nxt
    raise AssertionError('No short foreground bound')


def observed(root):
    """Distinguish a held reversal from an executable -1 at each layer end."""
    from joint import solo_focus_sections as sections
    result = {}
    for name,pin in sections.cpu.PINS.items():
        raw = (root/name).read_bytes()
        assert sha256(raw).hexdigest()==pin
        d = json.loads(raw)
        start = d['states'][4]['at']
        job = dict(d,case='mesh',pulses=[p for p in d['pulses'] if p[0]>start],
                   checkpoints=d['checkpoints'][:-1])
        corners = sections.turns.layers.xyz.check(job)
        _,maximum = sections.layers(d,corners)
        ports = d['controls']
        lag = []
        for row in corners[3::4]:
            i = bisect_left(ports,[row[0]])
            assert 0<i<len(ports) and row[6:8]==[-1,0]
            assert ports[i-1][1]&0x54==4 and ports[i][1]&0x54==20
            lag.append(ports[i][0]-row[0])
        assert len(lag)==16 and max(lag)==maximum==lag[-1]
        result[name] = [min(lag),max(lag[:-1]),lag[-1]]
    return result


def run(path,pin):
    with path.open('rb') as f:
        assert file_digest(f,'sha256').hexdigest()==pin
    img = hand.cold_boot.linked.Image(path,interval.BOARD)
    assert img.code[PUMP][1:3]==('call',('0x9df2',))
    cli = release.gate(img)['cycles'][0]
    assert cli==[60,89,91]
    calls = [chain(img,*args) for args in product((-1,1),(None,0x168f,0x46a),(False,True),(0,40))]
    assert len(calls)==24 and sum(calls)==54
    last = release.terminal.DRAIN
    assert last==18530
    ready = [prefix(f)+max(cli)+last for f in (83,31)]
    assert ready==[38181,38129]
    return dict(cases=len(calls),throughStep=sum(calls),fromM400=ready[0],fromReturn=ready[1],
                maxPendingTests=1+last//(31+min(cli)))


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit('Supply #2995, #3000, trace directory with assertions enabled')
    a,b = (run(Path(path),pin) for path,pin in zip(sys.argv[1:3],PINS,strict=True))
    assert a==b
    print(json.dumps(dict(a,layers=observed(Path(sys.argv[3]))),sort_keys=True))
