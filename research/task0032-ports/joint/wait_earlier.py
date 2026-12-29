"""X44. Intervening regular Timer1 waits between stationary release and the cut."""
from itertools import product
from pathlib import Path
import json
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from joint import wait_clamp as clamp, wait_close as close

s,z = close.span,clamp.z
A,B,O,D = clamp.A,close.B,close.O,close.D
TX,GAP = clamp.SERIAL,clamp.GAP
TICK = close.settle.release.PERIOD
PERIOD = z.PERIOD


def shape():
    rows = [clamp.own(d,same,late) for (_,_,d),same,late in product(z.MODES,(0,1),(0,1))]
    places,probes = zip(*rows)
    assert {p[0] for p in places}=={165}
    return dict(first=165,last=min(p[-1] for p in places),latest=max(p[-1] for p in places),
                gap=max(b-a for p in places for a,b in zip(p,p[1:])),
                count=max(map(len,places)),own=min(p[-1]+112 for p in probes),
                sample=max(p[-1] for p in probes))


def carry():
    """A B or O carried into f must have survived the last X openings."""
    four = close.ret.PLACES[-4:]
    assert four==(28,29,31,36)
    # From the first of four up to the fourth choice, at most
    # one D and two Bs. The final two cannot both go to A.
    assert four[-1]-four[0]+3*B<min(2744,4096)
    assert B>=max(D,A,O,TX,z.R)
    def age(n):
        return 1+max(1001,n*B+close.TAIL+close.SAMPLE)
    return dict(pwm=age(2),overflow=age(4))


def first_wait():
    """Include a carry and all openings, independent of the PWM phase."""
    r,age = shape(),carry()
    assert (r['latest'],r['count'],r['sample'])==(437,11,943)
    assert (age['pwm'],age['overflow'])==(1217,2063)
    # Even a complete B and the single longest foreground gap
    # leave room to install the temporary TOP above the old one.
    assert B+GAP+163+clamp.SKEW<clamp.c.SHORT
    assert z.R<=TX<O<A
    # At the first repeated A/B/O at most a carry and ten
    # earlier slots have been charged. Even for a straddling A
    # its RETI cannot precede f. B and O are bounded from their flags.
    delay = GAP+A+B+O+(1+r['count']-3)*TX
    before = r['latest']+delay-TX
    assert before==2255<clamp.bridge.A_SPACE
    assert before+age['pwm']<4096 and before+age['overflow']<16384
    sample = r['sample']+delay+clamp.SKEW
    assert delay==1902 and sample==2849<3000-128
    return dict(carried=age,beforeRepeat=before,delay=delay,
                lastProbe=sample,periodMax=max(3000,sample+128)+1)


def several(f,t,end=-6220):
    """Bound P absolutely and relative to the second waiting match t."""
    if t>clamp.M15 or t-f<PERIOD or end>-6220:
        raise ValueError('Expected two regular waits before entry 16')
    r = shape()
    # If the exceptional foreground gap ends with selection of
    # Timer1 at f, three full waits still precede the heater call.
    fg = max(f+z.GAP,min(f+GAP,end-3*r['own']))
    d = fg+r['first']
    relative = GAP+r['first']-PERIOD
    until = s.SAMPLE['D']+1+42*TICK
    assert relative+until<r['last'] and d<=t+relative
    assert t+relative+D<t
    # Both counter sampling endpoints. No rounding needed for the
    # proof. Keep the rounded endpoint as an independent comparison.
    flag = d+until
    first = max(t+B+z.GAP,end)+r['first']
    def selection(when):
        return max(first,when+B+r['gap']+1)
    return dict(direction=d,flag=flag,flagRelative=relative+until,first=first,
                pulse=selection(flag),roundedPulse=selection(flag//TICK*TICK))


def bounds():
    if not __debug__:
        raise ValueError('Use active assertions')
    prior = close.settle.bounds()['paths']
    assert (PERIOD,z.GAP,TICK,GAP)==(3001,163,64,381)
    r = shape()
    assert (r['last'],r['gap'],r['own'])==(430,200,1038)
    simple = {}
    for item in prior:
        if item['path']=='D':
            k = item['entry']
            latest = s.MATCHES[k]-PERIOD+GAP+r['first']
            margin = item['previous'][0]-latest
            simple[k] = dict(latest=latest,margin=margin)
    assert [simple[k]['margin'] for k in (15,16)]==[88,95]
    dp, = [v for v in prior if v['path']=='DP']
    assert dp['entry']==16 and dp['pending']==2
    one = first_wait()
    # Just one full wait. No earlier correction-only split in this case.
    f = clamp.M16-one['periodMax']
    assert f==clamp.M15 and dp['directionBy']+D<f<dp['previous'][0]
    latest = close.bound(15)['latest']
    one.update(match=f,required=f-dp['directionBy'],available=latest,
               margin=f-dp['directionBy']-latest)
    assert one['margin']==37
    # With at least two waits the latest possible second match is
    # M15. All absolute cutoffs are monotone in f, t and gap end.
    many = several(f-PERIOD,f)
    many['margin'] = dp['previous'][0]-many['pulse']
    assert (many['flagRelative'],many['pulse'],many['roundedPulse'])==(370,-5186,-5200)
    assert many['margin']==73
    return dict(openings=r,direction=simple,one=one,many=many)


def evaluate(root,inputs):
    # Check the nine foreground paths again and exercise both branches
    # of the deadline computation on either side of the nominal period.
    control = s.foreground(inputs)
    assert max(control['exceptions'])==(-6220,GAP)
    clamp.c.anchors(root)
    slots = first_wait()
    img = inputs[1]
    cases = dict(late=0,future=0)
    for mode,state,amount in product(z.MODES,clamp.STATES,(322,400)):
        _,q,_ = clamp.own(mode[-1],state>=128,False)[1]
        entry = B+GAP
        for delay in (entry,slots['delay']+clamp.SKEW):
            for remain in (q+delay,q+delay+1,2999,3000,3001,6002):
                cpu = clamp.Probe(img)
                key = cpu.check_path(inputs,mode,state,amount,remain,entry,top=1000,extra=delay-entry)
                assert key in cases and cpu.top<=3000 and (cpu.top==3000)==(remain>=3000)
                assert cpu.samples[z.PROBES[-1]]<=slots['lastProbe']
                cases[key] += 1
    assert cases==dict(late=192,future=960)
    return dict(control=control,cases=cases)


def check(root,*paths,jobs=4):
    proof = bounds()
    rows = clamp.c.pair.collect(root,*paths,jobs=jobs,evaluate=evaluate)
    assert len(rows)==len(clamp.c.pair.ORDER) and all(row==rows[0] for row in rows)
    first,pcs = rows[0]
    assert {0xe792,0xe83c,0xe854,0x3108e,0x31090,0xec26}<=set(pcs)
    return dict(builds=list(clamp.c.pair.ORDER),proof=proof,perImage=first,
                distinctFetchedAddresses=len(pcs),conditional=True,regularWaits=True,
                runHistory=False,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
