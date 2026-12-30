"""X44 #2995. B29716 inside N123, with the full thermal foreground enabled."""
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxturnspan as turn, wait_rxshiftgrid as grid

s,v,rx,prev,tail = turn.s,turn.v,turn.rx,turn.prev,turn.tail
pulse = prev.pulse
FRONT = (392,394,396,398,400,402,404)
BED = (368,370,372,374,376,378,380)
LIMIT = 1258


def capacity(period,minimum,after,front,fresh,age):
    """First read with OFF and one B. Test every feasible distance from
    the old TCNT1 anchor to the selection of a fresh Timer1."""
    if not (period>=2772 and minimum>4517 and 0<after and 0<front and 0<fresh and 0<age):
        raise ValueError('Missing post-pulse Timer1 bounds')
    proofs = []
    for t,b,prior in ((7680,345,((4517,270),)),(11520,339,((4517,270),(8613,345)))):
        margins = []
        for before in (0,pulse.OFF,b,b+pulse.OFF):
            # Charge the full service if it started before F, even if it
            # was already active at t. Only the rest can still follow F.
            lag = LIMIT+1-(fresh+pulse.OFF+b-before+v.READ)
            if not 0<lag<=prev.hot.selection():
                raise ValueError('Inconsistent residual work')
            best = None
            for distance in range(period-4,21*v.FRAME+prev.hot.selection()-minimum+1):
                duration = distance-lag
                start = max(minimum,t-duration)
                earlier = sum(fee for flag,fee in prior if start<=flag+age)
                work = after+front+pulse.PULSE+before+earlier+tail.serial(duration)['clocks']
                if work>=distance:
                    raise ValueError('Possible delayed read with both Timer1 calls',t,distance,before)
                if best is None or distance-work<best[0]:
                    best = [distance-work,distance,start,earlier]
            if best is None:
                raise ValueError('Missing anchor distances')
            margins.append(best)
        proofs.append(dict(first=t,fee=b,margins=margins))
    return proofs


def assumptions(row,calendar,paths,front,clock,model):
    shape = model.bind(row)
    first = row['firstByte']
    if (row['packet']!=123 or first!=grid.TIMES[0] or row['step']!=3657
            or row['nextT']!=first+1104 or row['nextA'] is not None
            or (shape['first'],shape['stop'])!=(3658,3663)
            or shape['base']!=[3659] or clock['booking']!=3659 or clock['flags'][1]<first+4444
            or clock['flags'][-1]<=prev.hot.last(first)+rx.p.TAIL
            or tuple(front) not in (FRONT,BED)):
        raise ValueError('Different thermal window or pulse position')
    b,o = calendar
    if (b!=[(29716+i,first+421+i*4096,p) for i,p in enumerate((280,270,345,339))]
            or o!=[(8058,first+357,80)]):
        raise ValueError('Different B/O phase')
    service = tail.tail.n.response(rx.costs(paths,front,True),345,85,rx.GAP)
    if (clock['service']!=service or clock['wide']!=rx.costs(paths,front,True)
            or clock['pulse']<first+4971 or clock['off']!=clock['pulse']+rx.GAP
            or max(service['compb'],service['overflow'])+421>=4444
            or 4517+service['compb']>=7680 or 8613+service['compb']>=11520
            or rx.p.TAIL-v.READ+pulse.PULSE>=rx.GAP):
        raise ValueError('Different response or pulse assumptions')
    # OFF during a first read with a returning and a fresh Timer1 implies
    # a completed pulse. The returning call is X3659 or a later step.
    later = range(3659,shape['stop'])
    group = [paths[model.name(k,d)] for k in later for d in (0,2)]
    period = min(model.period(k) for k in later)
    minimum = clock['flags'][1]-first+min(q['anchor'][0] for q in group)
    after = max(q['afterAnchor'] for q in group)
    fresh = max(q['fresh'][2] for q in group)
    # A previous B pending at the mask-protected anchor cannot predate
    # the current Timer1 entry. Even with one A it wins a prior opening.
    if any(q['minimum']<=5 or not q['fresh'][1]<q['anchor'][0] or
           not 0<q['afterProbe']<128 for q in group):
        raise ValueError('Missing pre-anchor openings')
    age = max(s.TX,v.RX,85)+pulse.PULSE+max(max(q['old'][1],q['ret'][1]) for q in group)
    if age+pulse.PULSE>=rx.GAP or age>=grid.t.poll.GRID or not 1<=fresh<rx.GAP:
        raise ValueError('Multiple services before the anchor')
    return capacity(period,minimum,after,front[2],fresh,age)


def reads(row,calendar,paths,front,clock,model):
    proof = assumptions(row,calendar,paths,front,clock,model)
    first = row['firstByte']
    b,o = calendar
    wide = clock['wide']
    single = rx.costs(paths,front,False)
    service = clock['service']
    by = {q:[0]*3 for q in (0,pulse.PULSE,pulse.OFF)}
    critical = []
    for i in range(22):
        t = first+i*v.FRAME
        for k in range(min(3,22-i)):
            until = t+prev.rank(k)-v.READ
            extra = (prev.eligibility(b,t,until,service['compb'])+
                     prev.eligibility(o,t,until,service['overflow']))
            choices = [(0,wide)]
            if clock['pulse']<=until:
                choices.append((pulse.PULSE,clock['inside']))
            if clock['off']<=until:
                if k==0 and extra:
                    if not (extra==[(29718,345)] and i>=12 or extra==[(29719,339)] and i>=18):
                        raise ValueError('Different OFF overlap')
                    critical.append(i)
                    # No old+fresh or no simultaneous OFF and B.
                    one = s.TX+single[2]+pulse.OFF+extra[0][1]+v.READ
                    fewer = s.TX+wide[1]+max(pulse.OFF,extra[0][1])+v.READ
                    if max(one,fewer)>LIMIT:
                        raise ValueError('Uncovered single Timer1 case')
                    by[pulse.OFF][0] = LIMIT
                else:
                    choices.append((pulse.OFF,wide))
            for a,curve in choices:
                if len(curve)!=6 or min(curve)<=0 or curve!=sorted(curve):
                    raise ValueError('Missing opening prices')
                work = s.TX+v.READ+k*v.RX+a+sum(c for _,c in extra)+curve[k+len(extra)+bool(a)]
                if work>prev.rank(k):
                    raise ValueError('Unproved read',i,k,a,work)
                by[a][k] = max(by[a][k],work)
    return dict(byRun=list(map(max,zip(*by.values()))),classes=by,critical=critical,capacity=proof)
