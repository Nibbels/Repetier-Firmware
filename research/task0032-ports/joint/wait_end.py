"""X44. Reverse steps at a standing X exit and the six pulse-free Z compares."""
from contextlib import redirect_stdout
from itertools import product
from math import isqrt
from pathlib import Path
import json
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from joint import wait_forward as forward, wait_supply as supply, wait_replay

end,interval,pair = forward.end,forward.interval,forward.pair
bridge,z = supply.bridge,supply.z
PIN = '46feeeb64901804f870ece38c83580bed27f103115ac5cc89b64f13379a89a94'
FIRST,RESPONSE = 19585,4234
MAX_SLOPE = 480000
LIMIT = 512


def speed(k):
    return min(end.V_MAX,isqrt(k*MAX_SLOPE))


def due(elapsed,block):
    """Credit no pulse right at the cut."""
    return max(0,end.ceil(elapsed-FIRST,block))


def reverse(i,last,publication):
    """Most negative balance at a stationary release. Ignore positive bookings."""
    if type(i) is not int or i not in interval.INTERVALS or not 0<publication<last:
        raise ValueError('Bad interval or X release bounds')
    block = RESPONSE+(i+2)*64
    cost = 0
    bounds = []
    # G1s have at least two X pulses. In the first d-1 complete
    # gaps, G1 boundaries can suppress at most positions 2,4,6,...
    # in decreasing order of the lower time credited to the gaps.
    for d in range(LIMIT+1):
        if d==2:
            cost = last
        elif d>2 and (d-1)%2:
            cost += end.ceil(end.CLOCK,speed(d-1))
        elapsed = last-publication if d==1 else cost
        old = min(end.CAP,end.ceil(end.LARGE*speed(d+1),end.Q))
        bounds.append(1+old-due(elapsed,block))
    assert due(cost,block)>=end.CAP  # all longer suffixes, whatever the speed
    return dict(block=block,release=bounds[0],penultimate=bounds[1],
                earlier=max(bounds[2:]),longSuffix=cost,limit=LIMIT,maximum=max(bounds))


def prices(i=36,*,pwm=423,longest=381,costs=(262,262,262)):
    """Bound a final group of up to three eligible backward steps."""
    if i not in interval.INTERVALS or not z.GAP<=longest or pwm<z.O:
        raise ValueError('Bad timer premise')
    # A cannot be overtaken by another B or another foreground
    # instruction at an eligible boundary. One exceptional gap in
    # total, including the first when Timer1 #11 has just matched.
    first_open = 165
    assert all(z.slots(d)[0]==first_open for _,_,d in z.MODES)
    gate = pwm+608+z.GAP+first_open
    wait,direction,pulse = costs
    response = gate+pulse+9
    extra = longest-z.GAP
    # Initial positive W and active mask means a retained compare,
    # already pending or due within two ticks. No old B or Timer1.
    assert 2*64<first_open and z.O>=max(z.R,74)
    retained = z.O+z.GAP+first_open+wait+9
    # After an A already in progress, no positive wait word remains.
    # Otherwise budget the full 42 ticks to the next comparison.
    initial = max(retained,262,0)
    turn = 42*64+gate+direction+9
    first_step = 42*64+response
    step = (i+2)*64+response
    third = initial+extra+turn+first_step+2*step+1
    match = z.grid()['matches'][0]
    return dict(gate=gate,response=response,retained=retained,turn=turn,step=step,
                extra=extra,firstStep=first_step,secondBy=match+third-step,thirdBy=match+third)


def windows():
    grid = z.grid()
    assert grid['matches'][0]==-17966 and grid['oldO']<grid['matches'][2]
    assert bridge.prior_b(grid)==(-3594,-3355)
    assert grid['matches'][-1]+z.PERIOD==-2961 and grid['pwm'][-1]+4096==-1280
    # Repeat the last pre-grant bound without requiring a previous
    # E selection in any specific interval. Keep the larger O bound
    # and reserve one position for O even though it has gone by #16.
    lag = 381+231+423+z.O+9*82
    assert lag==1884<grid['lag'] and lag+434-231<bridge.A_SPACE
    assert lag+1042-2961==-35<0
    assert max(supply.counts.B)==423 and supply.counts.A==231
    for _,_,d in z.MODES:
        slots = z.slots(d)
        assert max(b-a for a,b in zip(slots,slots[1:]))<=197
        assert slots[-1]+608==1040+d
    assert (end.CAP,end.LARGE,end.Q,end.V_MAX,end.G)==(34,152,65536,14939,457140)
    return dict(lag=lag,latestReturn=lag+1042-2961)


def probes(img):
    hand = forward.hand
    profiles = 0
    observed = {k:set() for k in ("wait","direction","pulse","idle")}
    for i in interval.INTERVALS:
        for p,d,w in product(range(-3,1),(-1,0,1),sorted(interval.wait_words(i))):
            c = hand.Cpu(img,q=p,direction=d,delta=0,armed=True)
            c.put(hand.E+5,i,4)
            c.put(hand.E+9,w,4)
            pulses = []
            while c.state()[-1]==7:
                assert len(pulses)<6
                waiting = c.state()[3]!=0
                pulses.append(interval.compare(c,i))
                # This harness reserves seven ticks before vector JMP.
                # The awake ATmega2560 uses five plus the same JMP.
                assert c.trace[:2]==[(4*21,7,0),(0xd8cc,10,0)]
                kind = 'wait' if waiting else 'pulse' if pulses[-1] else (
                    'direction' if c.state()[-1]==7 else 'idle')
                observed[kind].add(c.cy-2)
                assert c.state()[3]==0
            held = p==-1 and d!=-1
            assert c.state()[0]==(-1 if held else 0)
            assert pulses.count(-1)==(-p-int(held)) and not pulses.count(1)
            assert len(pulses)==bool(w)+int(p<=-2 and d!=-1)-p-int(held)+1
            profiles += 1
    assert profiles==168
    assert observed==dict(wait={156},direction={183},pulse={231},idle={145,168})
    return dict(profiles=profiles,costs={k:max(v) for k,v in observed.items()})


def check(root,*paths,motion=None):
    if not __debug__ or len(paths)!=4:
        raise ValueError('Expected four images with assertions enabled')
    root,*paths = [Path(p).resolve() for p in (root,*paths)]
    if motion is None:
        with redirect_stdout(sys.stderr):
            motion = forward.check(root,*paths)
    assert wait_replay.digest(motion)==PIN
    files = forward.sense.sources(root)
    order = forward.mesh.ordered
    order(files,'HAL.cpp','void ExtrusionOutput::startTimer(',
          'if (uint8_t(EXTRUDER_OCR - counter) > 1)',
          'EXTRUDER_OCR = counter + nextPhysicalEOffset(cooldownRemaining_);',
          'EXTRUDER_TIMSK = mask | _BV(EXTRUDER_OCIE);',
          'void ExtrusionOutput::serviceTimerCompare()', 'if (cooldownRemaining_)',
          'schedulePhysicalECompare(cooldownRemaining_);','if (direction_ == direction)',
          'Extruder::timedStep(pendingSteps_, remaining);','direction_ = direction;')
    order(files,'StepExecutor.cpp','inline void StepExecutor::updateAdvanceSteps(',
          'uint32_t(speed) * uint16_t(move.stepProfile.advanceL)',
          'Printer::extrusionOutput.trackLead(lead);')
    order(files,'ExtrusionOutput.h','void trackLead(uint32_t q)','int16_t(q >> 16)',
          'if (uint16_t(q) && steps<leadSteps_ && pendingSteps_<=0) ++steps;',
          'setLeadSteps(steps);')
    t = motion['timing']
    assert t['first']==FIRST and min(v[1] for v in motion['profiles'].values())>=2
    bounds = {i:reverse(i,t['lastGap'],t['publication']) for i in interval.INTERVALS}
    assert all((v['maximum'],v['penultimate'],v['earlier'])==(3,2,0) for v in bounds.values())
    case = prices()
    assert case['thirdBy']==-277 and case['secondBy']==-4339
    pair.bind(paths)
    ref = forward.hand.cold_boot.linked.Image(paths[0],interval.BOARD)
    results = []
    for k,path in enumerate(paths):
        img = pair.read(path,k,ref)
        img.code = pair.Instructions(img,ref)
        results.append((probes(img),img.code.used))
    assert all(r==results[0] for r in results)
    services,pcs = results[0]
    assert {0xd8cc,0xda80}<=pcs
    costs = tuple(services['costs'][k] for k in ('wait','direction','pulse'))
    timed = {i:prices(i,costs=costs) for i in interval.INTERVALS}
    assert [r['thirdBy'] for r in timed.values()]==[-555,-427,-299,-171,-43]
    return dict(builds=list(pair.ORDER),bounds=bounds,service=services,window=windows(),
                distinctAddresses=len(pcs),fixed36=case,timed=timed,conditional=True,runHistory=False,
                physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
