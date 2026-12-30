"""X44 #2995. Account for an old COMPB with the last part of its continuous wait."""
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxhighspan as h, wait_rxshiftgrid as grid

step = h.step
s,v,rx,prior,pulse = step.s,step.v,step.rx,step.prior,step.pulse
PAIR = ((30048,498),(8141,80))


def clipped(t,until,calendar,extra,clock):
    """For the first read with OFF. A B still interfering at t is pending or
    active throughout [start,t]. No new UART service can be selected there."""
    b,o = calendar
    (i,compb),(j,overflow) = extra
    f, = (at for n,at,fee in b if (n,fee)==(i,compb))
    start = max(f,until-rx.GAP+1)
    if (not f<=start<=t or until!=t+prior.hot.selection() or until-start>=rx.GAP
            or (j,f-64,overflow) not in o or f+clock['service']['compb']<t
            or prior.eligibility(b,start,until,clock['service']['compb'])!=[(i,compb)]
            or prior.eligibility(o,start,until,clock['service']['overflow'])!=[(j,overflow)]):
        raise ValueError('Unverified continuous wait from COMPB')
    wide = clock['wide']
    if (len(wide)!=6 or min(wide)<=0 or wide!=sorted(wide)
            or not v.RX<=s.TX<pulse.PULSE or max(overflow,pulse.OFF)>pulse.PULSE):
        raise ValueError('Invalid selection curve or ISR remainder')
    # B absent at t. Keep a full O and OFF. Otherwise debit at most
    # one new A (OFF) with an initial remainder up to PULSE at start.
    # An active B at start is already fully paid by compb.
    absent = s.TX+wide[2]+overflow+pulse.OFF+v.READ
    active = pulse.PULSE+wide[3]+compb+overflow+pulse.OFF+v.READ-(t-start)
    return max(absent,active)


def reads(first,calendar,clock,allowed=PAIR):
    """Assume one positive pulse within its Timer1, followed only by OFF."""
    if clock['pulse']+rx.GAP!=clock['off']:
        raise ValueError('Inconsistent earliest OFF')
    with patch.object(step,'carried',clipped):
        return step.reads(first,calendar,clock,None,allowed,carry=True)


def example():
    """Conditional arithmetic example. Motion, cuts and foreground are separate obligations."""
    first = grid.TIMES[13]
    calendar = grid.calendar(first-3092,first+rx.p.TAIL+21*v.FRAME)
    b,o = calendar
    assert b[2]==(30048,first+7645,498) and o==[(8141,first+7581,80)]
    wide = [555,557,558,734,791,793]
    service = h.tail.tail.n.response(wide,498,85,rx.GAP)
    earliest = first-974+2*(572+2953-4)+527
    clock = dict(service=service,wide=wide,pulse=earliest,off=earliest+rx.GAP,
                 inside=[240,242,244,349,406,408])
    result = reads(first,calendar,clock)
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                first=first,clock=clock,**result)


if __name__=='__main__':
    if not __debug__:
        raise ValueError('Enable assertions')
    print('WAIT_RXSHIFTCARRY',json.dumps(example(),sort_keys=True))
