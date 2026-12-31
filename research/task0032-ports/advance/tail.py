"""X44 #2995, exclude a held E singleton with a sufficient late X rate."""
from hashlib import file_digest
from itertools import product
import json
from math import isqrt
from pathlib import Path
import sys
from zipfile import ZipFile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from advance import release
from joint import wait_actual

t = release.terminal
hand,interval = release.hand,release.interval
G,Q = t.old.G,t.old.Q
# Earlier X rise, first low publication, minimum and maximum final gain.
SHORT = (6,1,147,152)
MIXED = (6,1,150,152)
LONG = (11,4,96,96)
CASES = dict(short=SHORT,mixed=MIXED,long=LONG)
SLOT,UPDATE = 0xc63,0x312a8


def root(d):
    return isqrt(G*d)


def duration(start,end):
    """X onset to X onset inside one final line, zero prefix credit."""
    return sum(t.ceil(2*t.old.CLOCK,root(d)+root(d-1))
               for d in range(end+1,start+1))


def windows(case,block,publication=t.PUBLICATION):
    """Continuous eligible demand until just before the low publication."""
    start,cut,lo,hi = case
    if root(cut)*hi>=2*Q:
        raise ValueError('Late target can still have an integer part of two')
    # A held positive singleton with q=-1 has h=2. It can become
    # eligible only when the integer part of the target reaches three.
    last = next(d for d in range(cut+1,start) if root(d)*hi>=3*Q)
    burst = interval.envelope(7307,block)[0]
    debt = 2+(t.wait_end.FIRST+burst)//block
    assert burst==block and debt==5
    times = (duration(start,cut),duration(start-1,cut)-publication,
             duration(last,cut)-publication)
    # Bring q to -2 from at most five, one or minus one.
    margin = [a-t.wait_end.FIRST-(steps-1)*block
              for a,steps in zip(times,(debt+2,3,1),strict=True)]
    if min(margin)<=0:
        raise ValueError('A STEP due exactly at the cut cannot be credited')
    assert all(t.wait_end.due(a,block)>=steps
               for a,steps in zip(times,(debt+2,3,1),strict=True))
    return dict(last=last,times=times,margin=margin,minimum=t.ceil(2*Q,lo))


def corridor(n,rate,case):
    """From any legal entry. Unflattened rest exit, ordinary target >= rate."""
    start,cut,lo,_ = case
    if n<=start or not 1<=rate<=t.old.V_MAX:
        raise ValueError('Invalid X line or target rate')
    lower = [isqrt(min(rate*rate,(n-d)*G,d*G)) for d in range(cut+1,start)]
    if min(lower)*lo<2*Q:
        raise ValueError('Cannot guarantee two steps of lead')
    return lower


def bounds():
    assert (G,Q,t.LAST,t.PUBLICATION,release.RESTART)==(457140,65536,47338,19551,11349)
    result = {}
    for name,_,_,lines in release.book.profiles.inputs.inputs():
        start,cut,lo,hi = case = CASES[name]
        n,e,gain = lines[-1]
        assert all(n0>=7*max(1,e0) and 0<=g<=hi for n0,e0,g in lines)
        assert lo<=gain<=hi and 0<e and (e-1)*n//e<=n-1-start
        periods = {}
        for i in interval.INTERVALS:
            block = release.R+(i+2)*64
            row = windows(case,block)
            threshold = row['minimum']
            prefix = start-1+t.ceil(threshold**2,G)
            assert n>=prefix and min(corridor(prefix,threshold,case))==threshold
            # q<=0 removes the positive case from release.deadline.
            debt = max(t.reverse(t.elapsed(),block,hi,t.PUBLICATION))
            assert debt==1+t.ceil(root(1)*hi,Q) and 2<=debt<=3
            limit = release.RESTART+(debt-1)*block
            assert release.ACTIVE+(debt-2)*block<limit
            assert release.STOP+(debt-1)*block<limit
            periods[i] = dict(margin=row['margin'],lastStep=limit)
        result[name] = dict(line=(n,e,gain),minimum=threshold,fromRemaining=prefix,
                            throughRemaining=cut+1,times=row['times'],
                            last=row['last'],pending=[-debt,0],periods=periods)
    return result


def lead(q,h,gain,speed):
    whole,frac = divmod(gain*speed,Q)
    return whole+int(frac!=0 and whole<h and q+h<=0)


def safe(q,d):
    return q<=-2 or (q in (-1,0) and d==-1)


def update(c,q,h,gain,speed):
    c.put(SLOT+58,gain,2)
    c.setpair(24,SLOT)
    c.setpair(22,speed)
    c.execute(UPDATE)
    new = lead(q,h,gain,speed)
    assert c.state()[:2]==(q+new,new) and (0x31318,0) in {(p,f) for p,_,f in c.trace}
    return new


def ramps(img,case):
    """Prepared final intervals, zero entry. Check every linked energy and period."""
    start,cut,gain,_ = case
    init = img.find('StepExecutor::initializeQueuedEnergy(')
    arm = img.find('StepExecutor::armQueuedEnergy(')
    clock = img.addr('StepExecutor::stepClocks')+11
    period = img.addr('StepExecutor::stepIntervalTicks')
    assert (init,arm,clock,period)==(0x2ceb2,0x2cc84,0x6a3,0x221)
    threshold = t.ceil(2*Q,gain)
    n = start-1+t.ceil(threshold**2,G)
    for target in (threshold-1,threshold,t.old.V_MAX):
        c = hand.Cpu(img,q=0,direction=1)
        for offset,value,width in ((3,0x99,1),(4,n,4),(48,G//2,4),(52,target,2),(58,gain,2)):
            c.put(SLOT+offset,value,width)
        previous = 0
        for d in reversed(range(n)):
            c.put(SLOT+60,d+1,4)
            c.setpair(24,SLOT)
            c.setpair(22,0)
            c.execute(init if d==n-1 else arm)
            energy = min(d*G,(n-d)*G,target**2)
            v = isqrt(energy)
            assert c.get(clock,4)==energy and c.get(clock+8,2)==v
            assert c.get(period,4)==t.ceil(2*t.old.CLOCK,previous+v)
            if cut<d<start:
                assert (v*gain>=2*Q)==(target>=threshold)
            previous = v
    return 3*n


def probes(img):
    assert img.addr('PrintLine::queue')==SLOT and img.find('StepExecutor::updateAdvanceSteps(')==UPDATE
    assert img.addr(release.book.profiles.book.OUTPUT)==hand.E
    assert img.find('ExtrusionOutput::drain(')==interval.DRAIN
    count = controls = 0
    for gain in (96,147,150,152):
        cut = (LONG if gain==96 else SHORT)[1]
        v = t.ceil(2*Q,gain)
        for q,h,d,speed in product(range(-4,1),range(5),(-1,1),
                                    (0,1,root(1)-1,root(cut),v-1,v)):
            if not safe(q,d):
                continue
            c = hand.Cpu(img,q=q,lead=h,direction=d,armed=True)
            new = update(c,q,h,gain,speed)
            if speed<=root(cut):
                assert new<=2 and q+new<=1
                for _ in range(6):
                    if c.state()[-1]!=7:
                        break
                    assert interval.compare(c,36)<=0
                    assert safe(c.state()[0]-new,c.state()[4])
                assert c.state()[-1]==5
            count += 1
        # Prepared source of a held step: just below a two-step floor.
        # Start with one positive step, raise the lead, serve both.
        c = hand.Cpu(img,q=1,direction=1,armed=True)
        assert update(c,1,0,gain,v-1)==1
        assert [interval.compare(c,36) for _ in range(3)]==[1,1,0]
        assert update(c,-1,1,gain,root(1))==1
        assert update(c,-1,1,gain,0)==0
        assert c.state()==(-1,0,0,0,1,0,5)
        release.drain(c)
        assert [interval.compare(c,36) for _ in range(3)]==[0,-1,0]
        controls += 1
    slots = sum(ramps(img,c) for c in CASES.values())
    assert (count,controls,slots)==(960,4,87)
    return dict(updates=count,heldControls=controls,armedSlots=slots)


def linked(rootdir,archive):
    with archive.open('rb') as f:
        if file_digest(f,'sha256').hexdigest()!=release.book.profiles.book.DIGEST:
            raise ValueError('Expected Arduino #2995')
    forward = t.wait_end.forward
    files = forward.sense.sources(rootdir)
    forward.anchors(files)
    order = forward.mesh.ordered
    order(files,'StepExecutor.cpp','clock.steps=(ceiling-1)/(acceleration<<1)+1;',
          'queuedExitEnergy=reserveQueuedExit(move);','const uint32_t left=uint32_t(move.stepsRemaining-1);',
          'const uint32_t end=PreparedQueuedProfile::boundedReducedEnergy(',
          'const uint16_t targetRate=queuedBrakeRequested()?0:queuedCadencePeriod;',
          'if (queuedOnRamp) {','end=clock.ticks-(move.lookahead.accelerationPrim<<1);',
          'end=next<targetEnergy ? next : targetEnergy;','end=queuedNextBoundary(move,targetEnergy);',
          'clock.peak=nextRoot;','const uint16_t completedRate=clock.peak;',
          'updateAdvanceSteps(*move,completedRate);','const bool reuse=completedRate')
    order(files,'ExtrusionOutput.h','void trackLead(uint32_t q)',
          'if (uint16_t(q) && steps<leadSteps_ && pendingSteps_<=0) ++steps;','setLeadSteps(steps);')
    with ZipFile(archive) as z:
        _,cost = t.old.timing(z)
        assert (cost['first'],cost['block'])==(t.wait_end.FIRST,release.R+38*64)
    img = hand.cold_boot.linked.Image(archive,interval.BOARD)
    return probes(img)


def infer(gaps,case=SHORT):
    """Lower rates from elapsed X times without access to the planner RAM."""
    start,cut,lo,_ = case
    if len(gaps)!=start-1-cut or any(type(x) is not int or x<=0 for x in gaps):
        raise ValueError('Expected one positive gap per rate')
    lower = []
    for d,gap in enumerate(gaps,cut+1):
        need = t.ceil(2*t.old.CLOCK,gap)-root(d-1)
        if need>root(d) or need*lo<2*Q:
            raise ValueError('X timing outside the sufficient corridor')
        lower.append(need)
    return lower


def trace(rootdir):
    result = {}
    for ms,(pin,_) in wait_actual.PINS.items():
        data = wait_actual.load(rootdir/f'pause-{ms}.json',pin)
        x = [t for t,axis,sign,rise,*_ in data['pulses']
             if t>data['commands'][7] and axis==0 and rise]
        assert data['ms']==ms and len(x)==9174 and data['commands'][-3]<x[-1]
        gaps = [x[-d]-x[-d-1] for d in range(2,6)]
        result[ms] = dict(gaps=gaps,lower=infer(gaps))
    return result


if __name__=='__main__':
    if not __debug__ or len(sys.argv) not in (1,3,4):
        raise SystemExit('tail.py [SOURCE ARDUINO_2995_ZIP [OBSERVE4]] with assertions')
    result = dict(profiles=bounds(),conditional=True,runHistory=False,
                  physicalAcceptance=False,releaseProof=False)
    if len(sys.argv)>=3:
        result['linked'] = linked(*(Path(x).resolve() for x in sys.argv[1:3]))
    if len(sys.argv)==4:
        result['observed'] = trace(Path(sys.argv[3]))
    print(json.dumps(result,sort_keys=True))
