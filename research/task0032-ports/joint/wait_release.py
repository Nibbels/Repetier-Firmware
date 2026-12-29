"""X44. Intersect the short Z histories with a stationary Advance release."""
from itertools import product
from pathlib import Path
import json
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from joint import wait_span as span

end = span.end
motion = end.forward
hand = motion.hand
PERIOD = 64
GAIN = 152
SPEED = end.speed(1)
INNER = 47338-19551
STILL = ((-2,1,-1),(-2,2,0),(-3,2,-1))


def lead(value,old,pending):
    whole,frac = divmod(value,65536)
    return whole+int(frac!=0 and whole<old and pending<=0)


def stopped():
    assert SPEED==692 and GAIN*SPEED==105184<2*65536
    # Cover all integer products in the envelope by quotient and
    # fractional/non-fractional status. Check a falling, equal or
    # growing lead for either sign of the pending balance, including zero.
    values = (0,1,65536,65537)
    for v,h,p in product(values,range(35),(-1,0,1)):
        new = lead(v,h,p)
        assert 0<=new<=2
        if new==2:
            assert h>=2 and p<=0 and p+new-h<=0
    # If DIR still needs changing at the entry, a preceding reverse
    # pulse is impossible during the final constant interval. For
    # h=2 and q=-2 use the one-sided rounding condition just checked.
    assert 42*64+end.RESPONSE+1==6923<end.FIRST<INNER
    allowed = []
    for q,h in product((-2,-3),range(3)):
        p = q+h
        assert p<=0 and (p<0 or h==2)
        if p>=-1:
            allowed.append((q,h,p))
    assert tuple(allowed)==STILL
    assert end.reverse(36,47338,19551)['maximum']==3
    return dict(last=INNER,settle=6923,held=allowed,productBound=GAIN*SPEED)


def older(flags,op):
    """Range of previous selections allowing either counter-read endpoint."""
    if op not in ('D','P') or not flags or any(t%PERIOD for t in flags):
        raise ValueError('Expected D or P and nonempty Timer0 grid')
    ticks = 42 if op=='D' else 38
    offset = ticks*PERIOD+span.SAMPLE[op]
    return min(flags)-offset-1,max(flags)-offset+PERIOD


def predecessors():
    need = list(span.targets().values())
    one = {op:older(need,op) for op in ('D','P')}
    assert one=={'D':(-5321,-4488),'P':(-5113,-4280)}
    # At #15 with three requests, the target can only be the second
    # pulse. The preceding one must use a flag too late to be forced
    # through the openings of #15 before its own selection window.
    lo,hi = one['P']
    allowed = {}
    for value in range(256):
        flag = span.s.phase.compare_flag(value)
        if flag<=hi and min(span.slots(flag,15,14),default=hi)>=lo:
            allowed[value] = flag
    assert allowed==dict(zip(range(126,146),range(-5504,-4287,64)))
    two = {op:older(list(allowed.values()),op) for op in ('D','P')}
    assert two=={'D':(-8329,-7048),'P':(-8121,-6840)}
    return dict(at16=one,at15=two,targets15=allowed,targets16=span.targets())


def bounds():
    if not __debug__:
        raise ValueError('Use active assertions')
    data = span.bounds()
    remaining = {}
    for k in span.MATCHES:
        cases = []
        for state in span.STATES:
            n,change,w = state
            if w:
                continue  # negative net debt implies a previous physical step
            for index,call in enumerate(span.row(k,state,fresh=change)['pulses'],1):
                if call['reason']=='open':
                    assert not change and not span.row(k,state,fresh=True)['open']
                    cases.append((n,index))
        remaining[k] = cases
    assert remaining=={12:[],13:[],14:[],15:[(3,2)],16:[(2,1),(3,1)]}
    return dict(short=data['shortFrom14'],stopped=stopped(),remaining=remaining,
                prior=predecessors())


def probe(img):
    slot = img.addr('PrintLine::queue')
    pc = img.find('StepExecutor::updateAdvanceSteps(')
    assert (slot,pc)==(0xc63,0x312a8)
    calls = 0
    # Representative products from both sides of the unit boundary.
    for rate,gain in ((0,152),(1,1),(431,152),(512,128),(432,152),(676,152),(692,152)):
        for p,h in product((-2,-1,0,1,2),range(35)):
            c = hand.Cpu(img,q=p-h,lead=h,direction=1,armed=True)
            c.put(slot+58,gain,2)
            c.setpair(24,slot)
            c.setpair(22,rate)
            c.execute(pc)
            new = lead(rate*gain,h,p)
            assert c.state()==(p+new-h,new,0,0,1,0,7)
            calls += 1
    # An outstanding A at the last publication sees zero or an
    # ineligible singleton. It stops. Release, then test the first
    # direction selection and the backward pulse sequence.
    paths = 0
    for (q,h,p),delta in product(STILL,range(256)):
        c = hand.Cpu(img,q=q,lead=h,direction=1,armed=True)
        assert c.state()[0]==p and not end.interval.compare(c,36)
        assert c.state()==(p,h,0,0,1,0,5)
        c.mem[0x47] = (c.mem[0x46]+delta)%256
        c.setpair(24,slot)
        c.setpair(22,0)
        c.execute(pc)
        assert c.state()==(q,0,0,0,1,0,7)
        assert (c.mem[0x47]-c.mem[0x46])%256==min(delta,2)
        assert len(c.samples)==1
        assert not end.interval.compare(c,36) and c.samples==[138]
        assert c.state()==(q,0,0,0,-1,0,7)
        for _ in range(-q):
            assert end.interval.compare(c,36)==-1 and c.samples==[186]
        assert c.state()==(0,0,0,0,-1,0,7)
        paths += 1
    assert (calls,paths)==(1225,768)
    return dict(rounding=calls,release=paths)


def evaluate(root,inputs):
    files = motion.sense.sources(root)
    motion.anchors(files)
    order = motion.mesh.ordered
    order(files,'StepExecutor.cpp','clock.peak=nextRoot;',
          'const uint16_t completedRate=clock.peak;', 'if (finished)',
          'return finishQueuedSegment(*move,directAnchor);',
          'updateAdvanceSteps(*move,completedRate);')
    order(files,'ExtrusionOutput.h','void trackLead(uint32_t q)','int16_t(q >> 16)',
          'if (uint16_t(q) && steps<leadSteps_ && pendingSteps_<=0) ++steps;',
          'setLeadSteps(steps);')
    return probe(inputs[1])


def check(root,*paths,jobs=4):
    proof = bounds()
    rows = end.pair.collect(root,*paths,jobs=jobs,evaluate=evaluate)
    assert len(rows)==len(end.pair.ORDER) and all(row==rows[0] for row in rows)
    first,pcs = rows[0]
    assert {0x312a8,0x31314,0x2ee78,0x2edac,0xda80,0xdae8}<=set(pcs)
    return dict(proof=proof,builds=list(end.pair.ORDER),distinctFetchedAddresses=len(pcs),
                perImage=first,conditional=True,runHistory=False,physicalAcceptance=False,
                releaseProof=False)


if __name__=='__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
