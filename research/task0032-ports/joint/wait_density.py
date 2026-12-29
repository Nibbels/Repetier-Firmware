"""X44. Compose terminal bookings, reverse service and the heater history."""
from argparse import ArgumentParser
from contextlib import redirect_stdout
from hashlib import sha256
from itertools import product
from math import ceil, floor, isqrt
from pathlib import Path
from zipfile import ZipFile
import json
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import step_run, wait_lastbook as book, wait_live

settle, end, anchor = book.settle, book.end, book.limit.a
PINS = dict(lastbook='11655603d271c70b2c0843e2f5193a8396e4f3d7355d997de80a16d4ed232a55',
            finish='d7fcce3d37c3df2f1e51a6316a04d6094c861058c07911bdc92ca78faf563d8a')
STATUS = dict(conditional=True,runHistory=False,physicalAcceptance=False,releaseProof=False)


def valid(q,d,w,cap=34):
    # At complete handoffs, a negative q implies a previous positive
    # pulse. No intervening reset, signed base reversal or owner change.
    return q>=-cap and (q>=0 or (w==0 and d!=0))


def transitions(gain=152):
    """Prove preservation under every positive booking and legal pulse."""
    assert end.interval.wait_words(36)=={0,36,40}
    cap = 14939*gain//65536
    assert 0<=cap<=16383 and cap+12+2<=32767
    assert all(settle.release.lead(14939*gain,h,p)<=cap
               for h,p in product(range(cap+1),(-1,0,1)))
    states = eligible = 0
    for q,h,d,w in product(range(-cap,13),range(cap+1),(-1,0,1),(0,36,40)):
        if not valid(q,d,w,cap):
            continue
        states += 1
        p = q+h
        old = settle.eligible(p,d)
        assert not old or (q<0 and w==0 and d)
        eligible += old
        # The upper q bound is proved by the work envelope. Even the
        # extra two steps must fit before that bound is reapplied.
        for b in (0,1,2):
            assert -32765<=q<=16382 and -32768<=p+b<=32767
            assert valid(q+b,d,w,cap) and valid(q+b,d,0,cap)
            assert old or not settle.eligible(p+b,d)
        sign = (p>0)-(p<0)
        if w or not p or (sign!=d and abs(p)<2):
            after,dir2 = q,d
        else:
            after,dir2 = q-sign*int(sign==d),sign
        assert valid(after,dir2,0,cap)
        assert old or not settle.eligible(after+h,dir2)
        # Lead does not change q or DIR. Only a decrease can start
        # reverse eligibility. Raising it by one suffices for monotonicity.
        assert old or not settle.eligible(p+1,d)
    return dict(states=states,reverseEligible=eligible,leadCap=cap)


def older(last,gain=152):
    """Minimum time over cuts, via two states for the preceding gap."""
    # The last gap belongs to one line. Any further gap can be a
    # boundary only if the previous one was not a boundary.
    cap = 14939*gain//65536
    paid,free = last,float('inf')
    upper = []
    for d in range(2,513):
        t = min(paid,free)
        count = max(0,ceil((t-19585)/6666))
        h = min(cap,ceil(gain*min(14939,isqrt(480000*(d+1)))/65536))
        upper.append(1+h-count)  # forward bookings can only reduce -q
        paid,free = t+ceil(16000000/min(14939,isqrt(480000*d))),paid
    assert count>=cap
    return max(upper),t


def reverse(gain=152):
    """No old bound on time between successive base bookings."""
    cap = 14939*gain//65536
    assert end.speed(1)*gain<2*65536 and end.speed(2)*gain<=3*65536
    for v,h,p in product((0,1,65536,65537),range(cap+1),(-1,0,1)):
        new = settle.release.lead(v,h,p)
        assert 0<=new<=2
        if new==2:
            assert h>=2 and p<=0 and p+new-h<=0
    ordinary = end.reverse(36,47338,19551)
    states = settle.idle()
    cut = states['cut']
    assert older(47338,gain)==(ordinary['earlier'],ordinary['longSuffix'])==(0,537708)
    assert older(47338-6923-262,gain)==(cut['earlier'],cut['longSuffix'])==(1,530523)
    assert states['oldLead']==3 and ordinary['maximum']==3
    assert cut['available']==47338-19551-6923-262
    assert cut['available']-cut['second']==91
    # An eligible onset at the last interior publication has q>=-4.
    # After two complete pulses another reverse pulse, if still
    # eligible, reaches q >= -1 before the final compare.
    assert 1+states['oldLead']-3==1
    assert cut['second']+cut['step']<47338-19551
    possible = set()
    for q,d,h in product(range(-cap,-1),(-1,1),range(3)):
        assert q+h<=0
        if not settle.eligible(q+h,d):
            possible.add((q,h,d))
    assert possible==set(states['states'])==set(settle.STATES)
    # Backward from the desired first pulse. This is the latest
    # selection of pulse 3, not the end of its ISR.
    latest = anchor.T-anchor.c.ret.clock()['short']-1
    assert latest-anchor.START==824<cut['stop']
    selected = cut['second']+38*64+3963+9
    margin = anchor.START-(latest-(47338-19551)+selected)
    assert selected==26915 and margin==48
    later = anchor.bounds()
    assert later['reuse']['one']==37 and later['reuse']['many']==95
    return dict(states=sorted(possible),earlier=cut['earlier'],secondSlack=91,
                beforeRelease=margin,afterRelease=later['reuse']['one'])


def bounds():
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    assert end.end.LARGE==152 and 14939*152//65536==end.end.CAP==34
    profiles = {}
    for ratio,rate,q in ((3,1684808,11),(5,book.UNIT,12)):
        assert book.clip.allowance('X',ratio,1)==rate
        assert book.clip.bound([('X',ratio,1,rate)],repeat=True)==(q,0)
        row = book.envelope(ratio,rate,q)
        assert row['freshMax']<=1 and row['priorMax']<=1
        profiles[ratio] = dict(ecmp=rate,cap=q,**row)
    assert book.CUT-settle.OWN-824>book.B==6666
    assert settle.LAST-settle.PUBLICATION-824>end.FIRST==19585
    return dict(forward=profiles,induction=transitions(),reverse=reverse())


def project(xs,targets,flow,advance):
    """Host geometry only. DigitFlow=1, positive requests above one step."""
    if len(xs)!=len(targets)+1 or not 33<=flow<=300 or not 1<=advance<=250:
        raise ValueError('Invalid X44 projection')
    f = wait_live.job.sense.f32
    old = rem = 0.
    lines = []
    for i,(x,e) in enumerate(targets):
        assert xs[i+1]==floor(wait_live.job.scaled(x)+.5)
        n = abs(xs[i+1]-xs[i])
        wanted = f(f(f(e-old)*f(flow/100))*280)
        if n<2 or not 1<wanted<n:
            raise ValueError('Expected stationary X input and no raw-axis gain adjustment')
        steps = floor(wanted+.5)
        rem = f(f(wanted-steps)+rem)
        carry = int(rem>=.5)-int(rem<-.5)
        rem = f(rem-carry)
        assert -.5<=rem<.5
        gain = int(f(f(wanted/n)*f(advance*f(65.536))))
        lines.append((n,steps+carry,gain))
        old = e
    return lines


def classify(rows):
    if not rows or any(n<2 or e<0 or e>=n or g<0 for n,e,g in rows):
        raise ValueError('Require positive X geometry, nonnegative E and gain')
    return dict(lines=len(rows),minimumX=min(n for n,_,_ in rows),
                sumX=sum(n for n,_,_ in rows),base=sum(e for n,e,g in rows),
                zeroE=sum(not e for n,e,g in rows),maxGain=max(g for n,e,g in rows),
                outside={r:sum(n<r*e for n,e,g in rows) for r in (3,5,7)})


def host_check(root,job,xs):
    """Use the existing host probe of the production quantizer with L=20."""
    records = book.motion.age.inputs.probe(root,[job])
    limits = {3:285,5:171,7:114}
    for flow in range(33,301):
        rows = project(xs,job[2],flow,20)
        controls = [tuple(map(int,next(records).split())) for _ in xs[1:]]
        assert rows==[(n,e,g) for n,_,e,g,_,_ in controls]
        data = classify(rows)
        for r,upper in limits.items():
            assert (data['outside'][r]==0)==(flow<=upper)
        assert (data['maxGain']<=152)==(flow<=100)
    speeds = list(map(int,records))
    assert len(speeds)==476 and max(speeds[:100-25+1])==14939
    return dict(rows=268*(len(xs)-1),densityThrough=limits,gainThrough=100)


def references(root,host=False):
    root = Path(root).resolve()
    files = book.motion.sense.sources(root)
    order = book.motion.mesh.ordered
    order(files,'ExtrusionPlanner.h','const float requestedSteps = requestedMM * flow * stepsPerMm;',
          'roundStep(requestedSteps, steps)', 'float remainder = (requestedSteps - steps) + stepRemainder_;',
          'if (remainder >= 0.5f)', 'else if (remainder < -0.5f)')
    order(files,'MotionPlanner.cpp','advanceL * 65.536f;', 'float advanceSteps = float(primarySteps);',
          'scale && eSteps <= 1.0f', 'advanceSteps = raw;', '(eSteps / advanceSteps) * scale;',
          'stepProfile.advanceL = uint16_t(gain);')
    order(files,'Commands.cpp','RMath::clamp(percent, 33, 300);', 'setFlowMultiplier(admitted / 100.0f);')
    saved = sys.path[:]
    try:
        sys.path.insert(0,str(step_run.support(root)))
        jobs = {r[0]:r for r in book.motion.age.inputs.inputs()}
        step_run.support(root)
    finally:
        sys.path[:] = saved
    layer = wait_live.layer(root)
    xs = wait_live.job.moves()
    _,_,targets,base = jobs['short']
    f = wait_live.job.sense.f32
    assert targets==[(f(i/5),f(i/80)) for i in range(1,257)]
    assert project(xs,targets,100,20)==base
    neutral = {k:classify(rows) for k,_,_,rows in jobs.values()}
    assert neutral['short']['sumX']==layer['path']['edges']==9174
    assert set(neutral)=={'short','mixed','long'}
    assert all(not data['outside'][7] and data['maxGain']<=152 for data in neutral.values())
    assert sum(g>0 and e==0 for n,e,g in jobs['mixed'][3])==16
    cases = {(f,l):classify(project(xs,targets,f,l)) for f,l in ((200,10),(285,7),(286,6),(101,20))}
    for key in ((200,10),(285,7)):
        assert cases[key]['outside']=={3:0,5:255,7:255} and cases[key]['maxGain']==152
    assert cases[286,6]['outside'][3]==3 and cases[286,6]['maxGain']<152
    assert cases[101,20]['outside'][7]==0 and cases[101,20]['maxGain']==154
    return dict(host=host_check(root,jobs['short'],xs) if host else None,neutral=neutral,
                controls={f'{f}/{l}':data for (f,l),data in cases.items()},
                geometryOnly=True,referenceZ=layer['gated300']['pending'])


def load(path,key):
    raw = Path(path).read_bytes()
    if sha256(raw).hexdigest()!=PINS[key]:
        raise ValueError(f'Unexpected {key} evidence')
    row = json.loads(raw)
    assert all(row[k] is v for k,v in STATUS.items())
    assert row['builds']==list(book.pair.ORDER)
    return row


def service(root,archive):
    """Recheck the interrupt and productive-work assumptions on Arduino."""
    root,archive = Path(root).resolve(),Path(archive).resolve()
    checks = []
    def inspect(g,start,ins,irq,*_):
        graph = book.clip.linked(g,start,ins,irq,archive)
        assert graph['bounds']['X']==[[3,1684808,11],[5,book.UNIT,12]]
        checks.append(end.end.publication(g,ins,irq['cost'],irq['target']))
    saved = sys.path[:]
    try:
        with redirect_stdout(sys.stderr):
            book.clip.f.density.reserve.phase.run(root,archive,follow=inspect)
            with ZipFile(archive) as z:
                irq,prices = end.end.timing(z)
    finally:
        sys.path[:] = saved
    own, = checks
    delay = end.end.response(irq,own)
    assert (own,delay)==(1284,settle.PUBLICATION)
    assert (prices['first'],prices['block'])==(end.FIRST,book.B)
    return dict(own=own,publication=delay,first=prices['first'],block=prices['block'])


def evaluate(root,inputs):
    files = book.motion.sense.sources(root)
    order = book.motion.mesh.ordered
    order(files,'StepExecutor.cpp','uint32_t(speed) * uint16_t(move.stepProfile.advanceL)',
          'Printer::extrusionOutput.trackLead(lead);','clock.peak=nextRoot;',
          'const uint16_t completedRate=clock.peak;','updateAdvanceSteps(*move,completedRate);')
    order(files,'ExtrusionOutput.h','q <= 16384 - count : q >= -32767 + count;',
          'void trackLead(uint32_t q)','int16_t(q >> 16)',
          'if (uint16_t(q) && steps<leadSteps_ && pendingSteps_<=0) ++steps;','setLeadSteps(steps);')
    img = inputs[1]
    slot,pc = img.addr('PrintLine::queue'),img.find('StepExecutor::updateAdvanceSteps(')
    assert (slot,pc)==(0xc63,0x312a8)
    calls = 0
    for rate,h,p in product((0,1,346,347,676,692,979,14939),range(44),(-2,-1,0,1,2)):
        c = settle.hand.Cpu(img,q=p-h,lead=h,direction=1,armed=True)
        c.put(slot+58,189,2)
        c.setpair(24,slot)
        c.setpair(22,rate)
        c.execute(pc)
        new = settle.release.lead(rate*189,h,p)
        assert c.state()==(p+new-h,new,0,0,1,0,7)
        calls += 1
    for e,count,extra in product((6,10),(1,2),range(4)):
        added,p = book.trial(img,e,189,count,extra)
        assert added==((1+int(extra==1))*(e==10),0,0) and p==-2
    return dict(rounding=calls,prepared=16)


def extended(root,paths):
    proof = dict(induction=transitions(189),reverse=reverse(189))
    assert proof['induction']['leadCap']==43
    assert older(40153,190)[0]==2 and 692*190>=2*65536
    xs = wait_live.job.moves()
    f = wait_live.job.sense.f32
    targets = [(f(i/5),f(i/80)) for i in range(1,257)]
    cases = {i:classify(project(xs,targets,i,20)) for i in range(33,301)}
    assert all((c['maxGain']<=189)==(i<=124) for i,c in cases.items())
    assert cases[124]['outside']=={3:0,5:0,7:87} and cases[124]['maxGain']==189
    assert cases[125]['maxGain']==191
    rows = book.pair.collect(root,*paths,evaluate=evaluate)
    assert len(rows)==len(book.pair.ORDER) and all(v==rows[0] for v in rows)
    per,pcs = rows[0]
    assert {0x312a8,0x2d450,0x2d4f0,0x2d0a2,0xec26,0xecda}<=set(pcs)
    return dict(gain=189,**proof,perImage=per,addresses=len(pcs),service=service(root,paths[0]),
                geometryOnly={i:cases[i] for i in (124,125)})


def check(root,lastbook,finish,*,host=False,images=None):
    proof = bounds()
    x,z = load(lastbook,'lastbook'),load(finish,'finish')
    assert x['graphRechecked'] and x['proof']['positiveAtReleaseOnlyHeld']
    assert x['proof']['profiles']==json.loads(json.dumps(proof['forward']))
    assert z['beforeReleaseMargin']==proof['reverse']['beforeRelease']==x['proof']['oldReverseMargin']
    assert z['afterReleaseMargin']==proof['reverse']['afterRelease']
    assert z['excludedUnderConditions']==3 and z['modelLossReproduced']
    data = dict(**STATUS,builds=z['builds'],inputs=PINS,proof=proof,references=references(root,host),
                excludedUnderConditions=3,modelLossReproduced=True,unconditionalPairReduction=0)
    if images is not None:
        data['extended'] = extended(root,images)
        assert data['extended']['reverse']==proof['reverse']
    return data


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('source')
    parser.add_argument('lastbook')
    parser.add_argument('finish')
    parser.add_argument('--host',action='store_true')
    parser.add_argument('--extended',nargs=4)
    a = parser.parse_args()
    print(json.dumps(check(a.source,a.lastbook,a.finish,host=a.host,images=a.extended),sort_keys=True))
