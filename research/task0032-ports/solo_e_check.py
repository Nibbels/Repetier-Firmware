"""Reconcile #2995 Solo E demand, OCR0A service, output pins and M400."""
import json
from bisect import bisect_right
from pathlib import Path
import sys
import solo_endpoint_ledger as endpoint
import solo_endpoint_pause_check as paused
from solo_e_levels import direction, ledger


def geometry(d, bases):
    # For each line derive the E raster independently of pending and lead.
    x = [t for t,axis,sign,rise,*_ in d['pulses'] if t>d['commands'][7] and axis==0 and rise]
    f = endpoint.book.f32
    last, e, carry, offset = 1432, 0, 0, 0
    expected = []
    for i in range(1,257):
        end = int(f(f(i/5)*f(152.38))+.5)
        n = abs(end-last)
        target = f(i/80)
        demand = f(f(target-e)*280)+carry
        amount = int(demand+.5)
        assert amount in (3,4) and n in ((1402,) if i==1 else (30,31))
        expected.extend(offset+j*n//amount for j in range(amount))
        last, e, carry, offset = end, target, demand-amount, offset+n
    assert len(bases)==len(expected)==896 and offset==len(x)==9174
    rows = d['rows']['17']
    starts = [a for _,a,b in rows]
    for t,j in zip(bases,expected,strict=True):
        k = bisect_right(starts,t)-1
        assert k>=0 and bisect_right(x,t)==j and starts[k]<t<x[j]<rows[k][2]
    return x


def transition(events, x):
    # N237 ends at X=44.6. The next booking occurs just before N238's
    # first X rise. Keep endpoints and the intervening E edges separate.
    index = 1402+6796-30
    left, right = x[index-1:index+1]
    interval = [(t-left,k,v) for t,k,v in events if left<t<right]
    base, = [t for t,k,v in interval if k=='base']
    def snapshot(at):
        b = lead = m = motor = 0
        for t,k,v in events:
            if t>at:
                break
            if k=='base':
                b+=v
            if k=='lead':
                lead+=v
            if k=='step':
                m+=v
            if k=='dir':
                motor=v
        return [b,lead,m,b+lead-m,motor]
    start, stop = snapshot(left), snapshot(right)
    assert start[0]==780 and stop[0]==781
    before = snapshot(left+base-1)
    first = next(t for t,k,v in events if t>right and k=='step' and v==1)
    return dict(gap=right-left,start=start,events=interval,before=before,
                stop=stop,nextPositive=first-right)


def replay(d, log, timing):
    assert len(d['commands'])==266
    result,events,x=replay_owner(d,log,timing,path=geometry,amount=896,segments=256)
    return dict(result,transition=transition(events,x),ms=d['ms'])


def replay_owner(d, log, timing, *, path, amount, segments):
    # Inputs are T1 base clocks and lead *arguments*, the foreground
    # drain entries and the selected COMPA invocation intervals. Predict
    # the whole linked transaction stream, including retained compares.
    begin, start, comp, mask, ocr, port = log['begin']
    assert d['commands'][6]<begin==d['packets'][0][1]-10000<d['commands'][7]
    assert [start,comp,mask,ocr,port]==['0000000000240000002400000000000104','00'*8,5,0,128]
    writes, entries = log['writes'], log['entries']
    assert all(begin<r[0]<log['end'][0] for r in writes+entries)
    for stream in (writes,entries,d['controls']):
        assert all(r[0]<s[0] for r,s in zip(stream,stream[1:]))
    bases = [t for t,pc,*_ in writes if pc==0x2d454]
    x = path(d,bases)
    drains = [t for t,pc,*_ in entries if pc==0x2eeb0]
    assert drains and d['commands'][-3]<d['depths'][-1][0]<drains[0]<=drains[-1]<d['commands'][-2]
    leads = [(t,arg) for t,pc,arg,i,k in entries if pc==0x2ee78 and k==17]
    timer = d['rows']['17']
    starts = [a for _,a,b in timer]
    def t1(t):
        k=bisect_right(starts,t)-1
        assert k>=0 and starts[k]<t<timer[k][-1]
        return k
    visits = {t1(t) for t,v in leads}
    assert len(visits)==len(leads) and {t1(t) for t in x}<=visits
    rows = d['rows']['21']
    assert begin<rows[0][1] and rows[-1][-1]<d['commands'][-2]
    todo = ([(t,'base',1) for t in bases]+[(t,'lead',v) for t,v in leads]+
            [(t,'drain',0) for t in drains]+[(a,'compare',(due,b)) for due,a,b in rows])
    todo.sort()
    expected, calls, pins, events = [], [], [], []
    def put(t,pc,a,val,k=17):
        expected.append([t,pc,a,val,0,k])

    def word(t,pc,a,value,k=17):
        assert -32768<=value<32768
        put(t-2,pc-(2 if k==21 else 4),a+1,(value>>8)&255,k)
        put(t,pc,a,value&255,k)

    def reset(t,pc,k):
        for j in range(4):
            put(t+2*j,pc+4*j,0xa3e+j,0,k)

    def counter(t):
        return (t//64-d['zero']//64)&255

    def match(t):
        return 64*(t//64+((ocr-counter(t))&255)+1)

    enable, v, pc = d['controls'][0]
    assert pc==0x30d10 and v&0x54==4 and begin<enable<bases[0]
    pins.append([enable,4,pc])
    p = lead = motor = retained = arms = 0
    cold = True
    due = None
    status = []
    for t,kind,arg in todo:
        if kind=='drain':
            calls.extend([[t,0x2eeb0,65280,0,0],[t+11,0x2ee78,0,0,0]])
            assert lead==0 and (not p or due is not None)
            put(t+36,0x2eed0,0xa43,int(bool(p)),0)
            status.append(p)
            continue
        if kind=='compare':
            stamp, end = arg
            assert due==stamp<=t and end-stamp<=timing['block']-38*64
            if not p or (motor!=direction(p) and abs(p)==1 and t<drains[0]):
                assert end==t+(168 if p else 145)
                put(end-41,0xdafc,0x6e,5,21)
                due = None
                continue
            if direction(p)==motor:
                assert end==t+231
                up = t+115
                pins.extend([[up,4+64*(motor>0)+16,0xda46],[up+31,4+64*(motor>0),0xda54]])
                events.append((up,'step',motor))
                p -= motor
                word(up+4,0xda4a,0xa35,p,21)
                reset(up+59,0xdaa8,21)
                offset = 37
            else:
                motor = direction(p)
                assert end==t+(180 if motor>0 else 183)
                change = t+(122 if motor>0 else 123)
                pins.append([change,4+64*(motor>0),0xdad4 if motor>0 else 0xdaf0])
                events.append((change,'dir',motor))
                put(end-56,0xdad8,0xa42,motor&255,21)
                reset(end-54,0xdadc,21)
                offset = 41
            ocr = (counter(end-47)+offset)&255
            put(end-43,0xd998,0x47,ocr,21)
            put(end-41,0xd99c,0x35,2,21)
            due = match(end-41)
            continue
        assert t<drains[0]
        if kind=='lead':
            calls.append([t,0x2ee78,arg,0,17])
            if arg==lead:
                continue
            word(t+12,0x2ee90,0xa37,arg)
            change = arg-lead
            lead = arg
            t += 22
        else:
            assert kind=='base'
            change = 1
        events.append((t,kind,change))
        p += change
        word(t,0x2d454 if kind=='base' else 0x2eea4,0xa35,p)
        if due is not None:
            continue
        call = t+(8 if kind=='base' else 6)
        calls.append([call,0x2edac,p&65535,0,17])
        if not p or (motor!=direction(p) and abs(p)==1):
            continue
        arms += 1
        clear = call+(42 if motor==direction(p) else 51)
        put(clear,0x2ee12,0x35,2)
        sample = counter(clear+1)
        if ((ocr-sample)&255)<=1:
            assert not cold
            retained += 1
            arm = clear+9
            due = match(clear)
        else:
            ocr = (sample+(37 if cold else 2))&255
            if cold:
                reset(clear+33,0x2ee5a,17)
            out = clear+(42 if cold else 22)
            cold = False
            put(out,0x2ee6c,0x47,ocr)
            put(out+2,0x2ee70,0x35,2)
            arm = out+5
            due = match(out+2)
        put(arm,0x2ee76,0x6e,7)
    assert due is None and not p and not lead and status[-1]==0
    assert calls==entries
    assert pins==[[t,v&0x54,pc] for t,v,pc in d['controls']]
    actual = []
    inhibit = 4
    relax = 0
    resets = 0
    for row in writes:
        t,pc,a,v,i,k = row
        if 0x7da<=a<0x7de:
            assert (pc,v,i,k)==(0x7914+4*(a-0x7da),0,0,0)
        elif a==0xa45:
            assert (pc,v,i,k) in [(0x313c4,0,0,17),(0x332ba,0,0,0)]
            inhibit = v
        elif a==0xa39:
            if k==17:
                assert (pc,v,i)==(0xec0c,relax-1,0) and v>=0
            else:
                assert (pc,v,i,k)==(0x23118,70,1,0)
                resets += 1
            relax = v
        elif a==0xa43 and pc!=0x2eed0:
            assert (pc,v,i,k) in [(0xa00a,0,0,0),(0xa062,0,1,0)]
            assert t<drains[0] or t>drains[-1]
        else:
            assert not inhibit
            actual.append(row)
    assert resets==segments and relax==0 and motor==-1
    assert len(expected)==len(actual),(len(expected),len(actual))
    for a,b in zip(expected,actual,strict=True):
        assert a==b,(a,b)
    stop, final, comp, mask, target, port = log['end']
    assert stop>d['commands'][-1]
    assert [final,comp,mask,target,port&0x54]==['00000000002400000000000000ff000100','00'*8,5,ocr,4]
    assert all(a[0]<b[0] for a,b in zip(events,events[1:]))
    result = ledger(events,drains[0],timing,x,amount=amount)
    steps = [t for t,k,x in events if k=='step']
    dirs = [t for t,k,x in events if k=='dir']
    setup = min(steps[bisect_right(steps,t)]-t for t in dirs)
    hold = min(t-steps[bisect_right(steps,t)-1] for t in dirs[1:])
    spacing = min(b-a for a,b in zip(steps,steps[1:]))
    assert setup>=40*64 and spacing>=36*64 and hold>=36*64
    assert steps[-1]<=drains[0]+result['bound']['drainToLast']
    return dict(result,firstBase=bases[0],secondBase=bases[1],firstRise=steps[0],
                directions=dirs,spacing=spacing,setup=setup,holdFromRise=hold,
                compares=len(rows),arms=arms,retained=retained,leadCalls=len(leads),
                maxResponse=max(b-f for f,a,b in rows),
                m400Wire=d['packets'][-3],m400=d['commands'][-3],lastX=x[-1],retire=d['depths'][-1][0],drains=drains,status=status,
                lastE=steps[-1],lastOwner=rows[-1][-1],m114=d['commands'][-2]),events,x


def negatives(d, log, timing):
    # Check the model itself, bypassing the equality check on baseline
    # traces. Each edit is undone even when the expected assertion fails.
    def write(pc):
        return next(r for r in log['writes'] if r[1]==pc)
    checks = [
        (write(0x2d454),3), (write(0x2ee90),3), (write(0xda48),0),
        (write(0x2ee76),3), (write(0xd998),3), (write(0xd99c),0),
        (write(0xdad8),3), (write(0x2eed0),3), (write(0x7914),3),
        (d['rows']['21'][0],0), (d['controls'][1],1),
        (next(r for r in log['entries'] if r[1]==0x2edac),2)]
    for row,i in checks:
        row[i]^=64 if row is d['controls'][1] else 1
        try:
            replay(d,log,timing)
        except AssertionError:
            pass
        else:
            raise AssertionError(('accepted mutation',row,i))
        finally:
            row[i]^=64 if row is d['controls'][1] else 1
    return len(checks)


def report(booking, reference, previous, observed):
    endpoint.terms(booking)
    timing = json.loads(booking.read_bytes())['timing']
    binary = json.loads(reference.read_bytes())
    paused.print_check.check(binary,'binary')
    results = []
    for ms,base,path in zip((0,200,275,500),previous,observed,strict=True):
        d = json.loads(path.read_bytes())
        log = d.pop('eLog')
        assert d==json.loads(base.read_bytes())
        summary = paused.inspect(d,ms,binary)
        result = replay(d,log,timing)
        assert result['transition']['gap']==summary['gap']
        assert result['paid']==896+2*summary['reverse']
        assert result['m114']-result['lastE']==summary['eMargin']
        results.append(result)
    return dict(build=2995,board='RF2000-X44',conditional=True,releaseProof=False,
                negativeChecks=negatives(d,log,timing),cases=results)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=11:
        raise SystemExit('Supply booking.json binary.json, four pause and four watch traces (0, 200, 275, 500)')
    booking, binary, *files = map(Path,sys.argv[1:])
    print(json.dumps(report(booking,binary,files[:4],files[4:]),indent=2))
