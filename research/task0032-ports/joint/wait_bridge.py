"""X44. Bound the handoff from the 15th waiting Timer1 to the 16th."""
from argparse import ArgumentParser
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_zbound as z

CREDIT = 16*z.PERIOD
E_SELECT = (-1785,-1720)
A_SPACE = 2321
SHORT_FROM,SHORT_GAP = -3500,5
SUFFIXES = (3500,2961,2460,2229,1921)
GAPS = (31,15,15,5,5)
MODES = tuple(m for m in z.MODES if m[0]&2)


def prior_b(grid):
    """Bound completion with and without a B selection inside Timer1 #15."""
    m13,_,m15 = grid['matches'][-3:]
    flag = grid['pwm'][-1]
    # Even a pending O must win by the third slot of #13. The earlier
    # B is served by #14 at the latest, as checked by z.grid().
    assert grid['overflow']<m13<m13+grid['lag']+167<m15
    assert (m15,flag)==(-5962,-5376)
    inside = m15+grid['last']
    # Assume B was not served in #15. If its flag was already pending
    # before the penultimate slot, only A could win there. Another A
    # at the very next slot would violate the separation from A-RETI.
    for _,_,d in z.MODES:
        p,q = z.slots(d)[-2:]
        assert q-p==1<A_SPACE
        assert p+m15<flag<m15+q+608
    # From the penultimate slot up to B or a second A, whichever comes
    # first. At most one A occupies either slot or the foreground.
    # B must be pending by the first foreground opportunity.
    in_slots = 1+z.A+z.R+608+z.GAP
    after = 1+2*z.R+608+z.GAP+z.A+z.GAP
    assert in_slots==1085<after==1330<A_SPACE
    outside = flag+max(in_slots,after)+z.B
    assert (inside,outside)==(-3594,-3355)
    return inside,outside


def bounds():
    if not __debug__:
        raise ValueError('Active assertions required')
    grid = z.grid()
    inside,outside = prior_b(grid)
    old_b = max(inside,outside)
    old_a = E_SELECT[1]-A_SPACE
    old_t1 = grid['matches'][-1]+grid['reti']
    match = grid['matches'][-1]+z.PERIOD
    assert (old_a,old_t1,match)==(-4041,-2986,-2961)
    assert max(old_a,old_b,old_t1)<match and match+z.PERIOD==40
    next_b = grid['pwm'][-1]+4096
    next_o = grid['overflow']+16384
    assert (next_b,next_o)==(-1280,2752)
    # Up to a first repetition of A or B, allow eleven nested services.
    # A serial service running at the match is charged separately.
    positions = [z.slots(d) for _,_,d in MODES]
    count = max(map(len,positions))
    nested = z.A+(count-1)*z.R
    # First use the long foreground gap, including an entire B among
    # the slots. This proves #16 finishes before zero without charging
    # either its minimum cost or the E pulse to the foreground suffix.
    assert -SHORT_FROM==SUFFIXES[0] and GAPS[0]<=z.GAP and z.R>=74 and count==11
    coarse = z.GAP+z.R+z.A+z.B+(count-2)*z.R
    end = match+coarse+max(s[-1] for s in positions)
    assert (coarse,end,end+608)==(1905,-622,-14)
    assert end<min(next_b+4096,next_o,E_SELECT[0]+A_SPACE)
    assert coarse<min(z.latest(d) for _,_,d in MODES)
    minimum = min(s[-1] for s in positions)+608
    assert minimum==1040 and E_SELECT[1]+231<0
    assert (-SHORT_FROM,-match,-SHORT_FROM-minimum,-SHORT_FROM-minimum-231,
            -match-minimum)==SUFFIXES and GAPS[-2:]==(SHORT_GAP,SHORT_GAP)
    selection = match,match+z.R+SHORT_GAP
    assert selection==(-2961,-2874) and selection[1]<E_SELECT[0]
    lag = selection[1]-match+nested
    last = match+lag+max(s[-1] for s in positions)
    assert (count,lag,last)==(11,1138,-1389)
    assert last<min(next_b,next_o,E_SELECT[0]+A_SPACE)
    assert lag<min(z.latest(d) for _,_,d in MODES)
    reti = last+608
    assert reti==-781<match+z.PERIOD
    return dict(insideB=inside,outsideB=outside,oldB=old_b,previousA=old_a,
                previousTimer1=old_t1,selection=selection,nextB=next_b,nextO=next_o,
                coarse=coarse,coarseReti=end+608,lag=lag,last=last,reti=reti)


def foreground(inputs):
    """Check all eligible gaps touching the indicated own-time suffixes."""
    _,img,ins,irq,edge = inputs
    rows = []
    for cls in (z.chain.prior.Hotend,z.chain.ack.Controller):
        for history in ('first','steady','slope'):
            c = cls(img)
            trace = c.profile(history)
            for (p,t,_),(q,u,_) in zip(trace,trace[1:]):
                assert u-t==edge(ins,irq['cost'],irq['target'],(p,),(q,))
            eligible = list(z.chain.ack.eligible(img,trace))
            for cli in c.starts:
                origin = cli-40
                times = [t-origin for t in eligible if t<=origin]
                assert (z.g.BEGIN,origin,1) in trace and times[-1]==0
                assert times[0]<-max(SUFFIXES)
                gaps = [max(u-t for t,u in zip(times,times[1:]) if u>=-span)
                        for span in SUFFIXES]
                rows.append(gaps)
    assert len(rows)==9 and tuple(map(max,zip(*rows)))==GAPS
    return dict(suffixes=SUFFIXES,gaps=rows)


def evaluate(root,inputs):
    result = bounds()
    img = inputs[1]
    part = z.Part(img)
    # Last selected instant and the maximum total delay are different
    # probes. The latter also covers the time of nested interruptions.
    delay = result['selection'][1]-result['selection'][0]
    segments = {}
    for mode in MODES:
        d = mode[-1]
        lags = (0,delay,result['lag'],result['coarse'],z.latest(d),z.latest(d)+1)
        normal,_,_,_,equal,_ = (z.Wait(img).replay(CREDIT,mode,t,inputs) for t in lags)
        for begin,end in z.SEGMENTS:
            key = (begin,end,normal.states[begin],normal.states[end],
                   normal.segment(begin,end),equal.segment(begin,end))
            if begin in segments:
                assert segments[begin]==key
            else:
                part.sweep(*key)
                segments[begin] = key
    assert tuple(segments)==z.PROBES and len(MODES)==2 and CREDIT==48016
    return dict(credit=CREDIT,bounds=result,full=6*len(MODES),foreground=foreground(inputs),
                samples=2873*len(segments),slots=[z.slots(d) for _,_,d in MODES])


def check(root,*paths,jobs=4):
    rows = z.pair.collect(root,*paths,jobs=jobs,evaluate=evaluate)
    assert len(rows)==len(z.pair.ORDER) and all(row==rows[0] for row in rows)
    first,pcs = rows[0]
    assert {*z.PROBES,0xe7ba,0xec26,0xe850,z.g.BEGIN,z.g.CLI,z.chain.ack.START}<=set(pcs)
    return dict(builds=list(z.pair.ORDER),distinctFetchedAddresses=len(pcs),perImage=first,
                conditional=True,prepared=True,runHistory=False,physicalAcceptance=False,
                releaseProof=False)


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('source')
    parser.add_argument('images',nargs=4,metavar='ZIP')
    parser.add_argument('--jobs',type=int,default=4)
    args = parser.parse_args()
    print(json.dumps(check(args.source,*args.images,jobs=args.jobs),sort_keys=True))
