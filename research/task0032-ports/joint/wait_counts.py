"""X44 #2995. Carry-in, timer prices and a continuous UDRE wait before CR16."""
from argparse import ArgumentParser
from contextlib import redirect_stdout
import json
from pathlib import Path
import runpy
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import solo_timer_chunks as chunks
from joint import wait_chain as chain, wait_series as series

prior,pwm = chain.prior,series.pwmprice
carry = chunks.hold.carry
A,O,RX = pwm.timer.A,pwm.timer.O,series.RX
FRAME,SHIFT = chain.FRAME,608
COUNTER,HEATER,ADC = 213,12,6
OCR = 192
B = (354,354,423,423)  # OCR0B divided by 64, in the four preceding B
O_ACK = 14473           # solo_timer_chunks, no mechanical return
A_GAP = 101+64*(36+1)+1
CUT = max(map(chain.deadline,prior.OFFSETS))
AGE = prior.START-CUT


def flags(next_flag,period,lifetime):
    """Previous flags with a possible nonempty service intersection."""
    if period<=0 or lifetime<0 or next_flag<prior.START:
        raise ValueError('Bad grid, lifetime or next flag')
    return list(reversed(range(next_flag-period,CUT-lifetime,-period)))


def prices(count):
    """Read the heater and ADC counters backwards from the prepared entry."""
    if type(count) is not int or count<0 or count>ADC:
        raise ValueError('Cannot rule out ADC reset')
    result = []
    for back in range(count,0,-1):
        phase = ((OCR-64*back)%256)//64
        old = (HEATER-2*back)%256
        if not old:
            raise ValueError('Cannot rule out heater frame')
        assert bool((old+2)&4)==(phase in (2,3))
        result.append(B[phase])
    return result


def received(duration,old):
    """Available bytes, excluding a read already in service at the cut."""
    if type(old) is not int or not 0<=old<=3 or duration<0:
        raise ValueError('Bad occupancy or duration')
    first = SHIFT if old==3 else 0
    return old+max(0,1+(duration-first)//FRAME)


def earliest(n):
    if type(n) is not int or n<1:
        raise ValueError('Bad byte count')
    return min(max(0,(SHIFT if old==3 else 0)+(n-old-1)*FRAME)
               for old in range(4))


def bounds(delta=0):
    """Pure conditional bound. Calls and ticks exclude Timer1 and UDRE."""
    if not __debug__ or type(delta) is not int or delta<0:
        raise ValueError('Active assertions and a nonnegative extension required')
    assert (CUT,prior.START,AGE)==(-15196,-3090,12106)
    assert (carry.WRITE_BY,carry.GRID,carry.WRAP)==(4032,4096,16384)
    assert (A,O,RX,A_GAP,FRAME)==(231,85,82,2470,640)
    b = flags((OCR+1-COUNTER)*64,carry.GRID,carry.WRITE_BY+carry.B)
    o = flags((256-COUNTER)*64,carry.WRAP,O_ACK+O)
    assert b==[-17664,-13568,-9472,-5376] and o==[-13632]
    costs = prices(len(b))
    # Charge all of a carry even if only its RETI touches the window.
    na = 1+(AGE+A)//A_GAP
    nr = 1+max(received(AGE,old) for old in range(4))
    calls = na+len(b)+len(o)+nr
    ticks = na*A+sum(costs)+len(o)*O+nr*RX
    assert (na,nr,calls,ticks)==(5,22,32,4598)
    # First repeat of A, third B or tenth choice, whichever comes first.
    # No non-nesting service is live at the first open instruction.
    slots = len(chain.OPEN)
    other = [A,*sorted(costs,reverse=True)[:2],O]
    needed = slots-len(other)
    assert needed==6 and min(other)>=RX
    tenth = chain.OPEN[-1]-chain.OPEN[0]+delta+sum(other)+(needed-1)*RX
    limit = earliest(needed)
    assert limit==1888<min(A_GAP,carry.GRID)
    return dict(cut=CUT,age=AGE,a=na,aGap=A_GAP,bFlags=b,bCosts=costs,oFlags=o,rx=nr,
                calls=calls,ticks=ticks,tenth=tenth,earliestRX=limit,excluded=tenth<limit)


def before11():
    """Optional longer autonomous interval. Warm() checks both curve rows."""
    match = 40-6*3001
    flag = bounds()['bFlags'][0]-carry.GRID
    target = prices(5)[0]
    assert (match,flag,target)==(-17966,-21760,423)
    assert A+carry.B+2<A_GAP  # A,B,A cannot fill a fresh Timer1 gate.
    times = []
    for b,(fragment,suffix,fg) in enumerate(((1814,1383,1002),(1910,1910,1008))):
        # If B is still running at the flag, start at that earlier B's
        # release. Charge it and a possible older carry (at most one
        # ADC publication). Only the former can displace an open slot.
        shift = b*carry.GRID
        a = 1+(match-flag+shift+A)//A_GAP
        kt = 1+a+b
        assert kt==(3,6)[b] and kt+1<=carry.LIMIT
        fixed = carry.LOWER+6+a*A+target+b*(1402+690)
        busy = max(fragment,suffix+fg+404)
        times.append(fixed+busy-shift)
    assert times==[3791,2782] and max(times)<match-flag
    return dict(flag=flag,match=match,fromFlag=times,latest=flag+max(times),
                margin=match-flag-max(times))


def service(root,observer,archive):
    """Run wait_series.service and price non-frame, non-publication B on its graph."""
    original = pwm.tables
    found = []
    def inspect(rows,entry,reti,**kw):
        if not kw:
            # Drop no state on the basis of event compatibility. The
            # publication marker and the later ADC reset give the same cut.
            for site in (0xe0c8,0xe102):
                result = original(rows,entry,reti,blocked={0xdf3a,site},test=None)
                assert result==(tuple(t+pwm.timer.RESERVE for t in B),)*3
                found.append(site)
        return original(rows,entry,reti,**kw)
    with patch.object(pwm,'tables',inspect):
        price,sites = series.service(root,observer,archive)
    assert found==[0xe0c8,0xe102] and {0xdf3a,*found}<=set(sites)
    return price,sites


def warm(root,archive):
    """Repeat the B induction and the no-mechanical-return column for O."""
    visits = []
    def inspect(raw,switched,fg,fragment,prefix,suffix):
        chunks.compare(raw,switched,fg,fragment,prefix,suffix)
        assert [(fragment[k],suffix[k],raw[k+1]) for k in (3,6)]==[
            (1814,1383,1002),(1910,1910,1008)]
        # Re-evaluate the ordinary O branch alone. It uses nine autonomous
        # A, four displacing B, and zero to two complete Timer1 gates.
        fixed = 111+6+1402+4*690+74+9*236
        rows = [fixed+fragment[16]]
        for m in range(3):
            kt = 17+m
            starts = 400*m+(prefix[kt] if m else 0)+(prefix[kt//2] if m==2 else 0)
            rows.append(fixed+suffix[15]+starts+fg[19-m]+404)
        visits.append(rows)
    chunks.structure(root,archive)
    before = sys.path[:]
    try:
        with patch.object(chunks.hold,'compare',inspect):
            chunks.hold.run(root,archive)
    finally:
        sys.path[:] = before
    assert visits==[[8504,10149,12575,O_ACK]]
    return visits[0]


def prepared(root,archive):
    """Bind the clocks and byte timing to the actual right-hand initializer."""
    _,img,*_ = prior.tx.inputs(root,archive)
    path = root/'tools/task0032/avr_peripherals.py'
    prior.g.base.verify(path,prior.g.wait_window.c.TIMER)
    device = runpy.run_path(str(path))['NormalTimer']
    c = prior.Slice(img)
    c.prepare_slice(5757,device,prior.g.receiver(root),1,False,False,False,None)
    assert c.cy==prior.ZERO+prior.START
    assert (c.get(0x4fb),c.get(0x4cd),c.get(prior.E+5,4))==(HEATER,ADC,36)
    assert c.timer.prescale==64 and c.timer.phase==0 and c.timer.counter_at(prior.ZERO)==COUNTER
    assert c.timer.ocr==[184,OCR]
    c.timer.advance(c.cy)
    assert not c.timer.flags
    for x in prior.OFFSETS:
        times = prior.frames(x)
        assert all(end-start==SHIFT for start,end,_ in times)
        assert all(y[1]-z[1]==FRAME for z,y in zip(times,times[1:]))


def vectors(root,archive):
    """Recheck RX and O prices and the minimum COMPA spacing on #2995."""
    build = pwm.timer.builds.inspect(archive)
    assert build.info['sha']==pwm.timer.m.COMMIT
    script = root/'tools/task0033/isr-candidates.py'
    prior.g.base.verify(script,pwm.timer.CANDIDATES)
    routes = runpy.run_path(str(script))['path_set']
    dis = build.listing.decode()
    assert sorted(p['cycles'] for p in routes(dis,23))==[80,O]
    rx = routes(dis,25)
    assert sorted(p['cycles'] for p in rx)==[66,66,79,RX]
    assert all(p['read_complete']==[33] for p in rx)
    # spacing.py uses the local interval.py by its unqualified name.
    before = sys.path[:]
    try:
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'advance'))
        from advance import spacing
        limits = spacing.prefixes(build.flash[:build.text_size])
        assert min(t for i,_,t,_ in spacing.gaps(*limits) if i==36)==A_GAP
    finally:
        sys.path[:] = before


def priced(root,observer,archive):
    if not __debug__:
        raise ValueError('Active assertions required')
    root,observer,archive = (Path(s).resolve() for s in (root,observer,archive))
    with redirect_stdout(sys.stderr):
        vectors(root,archive)
        prepared(root,archive)
        price,sites = service(root,observer,archive)
        curve = warm(root,archive)
    return dict(build=2995,pwm=price,pwmSites=len(sites),overflow=curve,proof=bounds(),
                before11=before11(),
                conditional=True,prepared=True,runHistory=False,physicalAcceptance=False,
                releaseProof=False),sites


def check(root,observer,archive):
    return priced(root,observer,archive)[0]


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('source')
    parser.add_argument('observer')
    parser.add_argument('archive')
    args = parser.parse_args()
    print(json.dumps(check(args.source,args.observer,args.archive),sort_keys=True))
