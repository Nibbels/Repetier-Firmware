"""X44. How late can ACK16 still be shifting before the candidate grant?"""
from argparse import ArgumentParser
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_bridge as bridge, wait_counts as counts, wait_shifts as shifts

z = bridge.z
prior = z.chain.prior
ack,pair = prior.ack,prior.pair
F,CUT = shifts.F,shifts.CUT
N = len(prior.packet.QUEUED)//3
CHARS = len(b'ok 16\r\n')
# Latest possible completion of LF15. Later byte positions, earlier
# offsets and nonzero N20-to-N21 pauses can only move it to the left.
LEFT = max(shifts.S)+max(shifts.X)-(N+1)*F
AGE = CUT-LEFT
PROFILES = ('first','steady','slope')
PATHS = {'solo':(prior.Hotend,0,(5757,6288,7603),(129,356,1126)),
         'dualHotend':(ack.Controller,0,(6264,6787,8082),(337,636,1428)),
         'dualBed':(ack.Controller,1,(12905,14013,16531),(4056,4812,6563))}


def mandatory():
    # The controller began before -3500 on its own. Pay at least the
    # whole preceding timer, E and B before using the five-cycle bound.
    fixed = min(z.slots(d)[-1] for _,_,d in z.MODES)+608+shifts.A+shifts.BMIN
    assert fixed==1501 and -bridge.SHORT_FROM-fixed==1999
    # At adjacent G1s, all five RX and at least four of five writing
    # TX are entirely on the right. First shift may already be loaded.
    first_rx = min(shifts.S)+min(shifts.X)-4*F
    assert CUT<first_rx<shifts.MATCH
    assert max(shifts.S)-shifts.STORE+shifts.TX<0
    right = fixed+5*shifts.RX+(shifts.NEEDED-1)*shifts.TX
    assert right==2207
    return fixed,right


def early(k,*,chars=CHARS,excess=214,a=5,rx=22,b=(354,354,423),o=85):
    """Elapsed bound for k long waits, counting a possibly unfinished last one."""
    if type(k) is not int or not 0<=k<=chars or min(excess,a,rx,o,*b)<0:
        raise ValueError('Bad count or cost')
    m = 4
    full = 1042
    # A timer not containing a stall start can contribute only one
    # prefix, at most through its tenth opening. At most k distinct
    # timers can contain a start, even with multiple stalls per timer.
    touched = min(m,k)
    timers = min(k*(full-165+433),touched*full+(m-touched)*433)
    other = z.grid()['carry'][1]+a*shifts.A+sum(b)+o+rx*shifts.RX
    calls = m+1+a+len(b)+1+rx
    return ((chars-k)*F+k*shifts.TX+shifts.G*(k+calls)+excess+other+
            timers)


def conditions():
    if not __debug__:
        raise ValueError('Active assertions required')
    assert (LEFT,AGE,N,CHARS)==(-15174,11974,22,7)
    grid = z.grid()
    bound = counts.bounds()
    handoff = bridge.bounds()
    assert bound['cut']<=LEFT<CUT<=bound['cut']+bound['age']
    assert grid['cuts'][1]==LEFT and grid['carry'][1]==184
    # Count intersections directly. Neither cut has to be in the foreground.
    assert 1+(AGE+counts.A)//bound['aGap']==5
    assert 1+max(counts.received(AGE,old) for old in range(4))==22
    assert counts.prices(3)==[354,354,423]
    assert grid['oldB']<LEFT and grid['oldO']<LEFT
    assert grid['pwm']==tuple(bound['bFlags']) and grid['overflow']==bound['oFlags'][0]
    assert grid['tenth']==1793<3*F and grid['reti']<z.PERIOD
    assert sum(LEFT<t<CUT for t in grid['matches'])==4 and CUT<shifts.MATCH
    assert (bound['a'],bound['rx'],counts.O)==(5,22,85)
    assert bound['bCosts'][1:]==[354,354,423] and max(counts.B)==shifts.BMAX
    assert counts.OCR//64==3 and counts.B[3]==423
    assert (counts.A,counts.RX)==(shifts.A,shifts.RX)
    assert handoff['selection']==(shifts.MATCH,shifts.timer()['selected'])
    assert handoff['nextB']==shifts.B and bridge.E_SELECT==(shifts.EARLY,shifts.LATE)
    assert bridge.SHORT_GAP==shifts.G
    required = shifts.check()
    assert required['starts']+required['follow']>len(b'ok 17\r\n')
    assert all(s+x-(j+N+1)*F<=LEFT for j in range(N) for s in shifts.S for x in shifts.X)
    # A longer gap due to the other heater still fits the original
    # induction because the non-publication B price is lower. The
    # old B at -21760 is assumed finished at #11 or checked separately.
    assert 381+shifts.BMAX<=z.GAP+z.B
    assert counts.before11()['latest']<grid['matches'][0]
    vals = [early(k) for k in range(CHARS+1)]
    wide = [early(k,a=6,rx=23,b=(423,)*3,o=111) for k in range(CHARS+1)]
    bed = [early(k,excess=795) for k in range(CHARS+1)]
    assert max(vals)==11157<max(wide)==11644<max(bed)==11738<AGE
    assert max(early(k,chars=8) for k in range(9))==11797<AGE
    assert max(early(k,chars=9) for k in range(10))>=AGE
    return dict(left=LEFT,cut=CUT,age=AGE,early=vals,margin=AGE-max(vals),
                relaxed=wide,relaxedMargin=AGE-max(wide),bed=bed,bedMargin=AGE-max(bed),
                requirements=required,
                adjacent=N*len(shifts.S)*len(shifts.X))


def profile(img,irq,ins,edge,history,path):
    cls,i,length,uncovered = PATHS[path]
    h = cls(img)
    trace = h.profile(history)
    for u,v in zip(trace,trace[1:]):
        assert v[1]-u[1]==edge(ins,irq['cost'],irq['target'],u,v)
    start = h.starts[i]
    zero = start-40
    assert zero==length[PROFILES.index(history)]
    assert (prior.g.BEGIN,zero,1) in trace and h.callsizes[i][1]>0
    points = [t for t in ack.eligible(img,trace) if t<zero]
    edges = [0,*points,zero]
    big = [(a,b) for a,b in zip(edges,edges[1:]) if b-a>shifts.G]
    extra = [381,22,163,15,15,15] if i else []
    assert [b-a for a,b in big]==[163,15,15,31,15]+extra
    assert sum(b-a-shifts.G for a,b in big)==(795 if i else 214)
    # The long hotend critical section must be past by compare #15.
    # From there bridge.prior_b uses the original 163-cycle bound.
    assert all(b-a<=z.GAP or b-zero<z.grid()['matches'][-1] for a,b in big)
    fixed,right = mandatory()
    assert big[-1][1]<zero+bridge.SHORT_FROM+fixed
    earliest = zero+CUT+right
    before = [t for t in points if t<earliest]
    # At most seven projected intervals including any current holding
    # register. A write in progress over the cut is allowed a full one.
    miss = ack.missed(before,CHARS+1)
    assert miss[CHARS]==uncovered[PROFILES.index(history)],(history,earliest,miss)
    spend = earliest+miss[CHARS]*66
    assert spend>AGE
    return dict(own=zero,shortSuffix=zero-big[-1][1],minimumPrefix=earliest,
                points=len(before),missed=miss[CHARS],withExtra=miss[-1],
                minimumLate=spend,margin=spend-AGE)


def evaluate(root,inputs):
    _,img,ins,irq,edge = inputs
    lower = [ack.shortest(img,v,irq['target']) for v in (17,21,22,23,25)]
    assert lower==[149,121,shifts.BMIN,80,66]
    proof = conditions()
    profiles = {path:{h:profile(img,irq,ins,edge,h,path) for h in PROFILES}
                for path in PATHS}
    return dict(proof=proof,profiles=profiles)


def check(root,*paths,jobs=4):
    rows = pair.collect(root,*paths,jobs=jobs,evaluate=evaluate)
    assert len(rows)==len(pair.ORDER) and all(row==rows[0] for row in rows)
    first,pcs = rows[0]
    assert {ack.START,ack.PID_CALL,prior.g.BEGIN,prior.g.CLI}<=set(pcs)
    return dict(builds=list(pair.ORDER),distinctFetchedAddresses=len(pcs),perImage=first,
                conditional=True,prepared=True,runHistory=False,physicalAcceptance=False,
                releaseProof=False)


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('source')
    parser.add_argument('images',nargs=4,metavar='ZIP')
    parser.add_argument('--jobs',type=int,default=4)
    args = parser.parse_args()
    print(json.dumps(check(args.source,*args.images,jobs=args.jobs),sort_keys=True))
