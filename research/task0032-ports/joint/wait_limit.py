"""X44. Relate a pair of physical E steps to the zero-lead publication."""
from pathlib import Path
import json
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from joint import wait_anchor as a

settle = a.c.settle
end = settle.end


def pair(q,h,first,second):
    """Necessary signs if only the old lead may be removed between pulses."""
    if first not in (-1,1) or second not in (-1,1) or h<0:
        raise ValueError('Two pulse directions and an unsigned lead are required')
    # No extra A between consecutive step services to change direction.
    return first==second and (q+h)*first>0 and (q-first)*second>0


def bounds():
    if not __debug__:
        raise ValueError('Use active assertions')
    short = a.c.ret.clock()['short']+1
    latest_x = a.T-short
    before = latest_x-a.START
    available = settle.LAST-before
    old = settle.idle()['cut']
    assert (latest_x,before,available)==(-961,824,46514)
    # Even if the target is inside the last X call the same lower
    # age applies. A forward pair needs q>=2 before the first pulse.
    burst,where,_ = end.interval.envelope(7307,old['step'])
    lag = end.FIRST+burst
    assert (where,lag)==(1,26251) and available>max(settle.PUBLICATION,lag)
    # With q<=-2 at the first selection the clock has already been
    # used in this epoch. A reverse pulse there needs continuous
    # eligibility from at least the last inner lead publication.
    assert old['stop']>before and old['earlier']==1
    assert old['available']>old['second'] and old['step']==6666
    cap = end.end.ceil(end.speed(2)*end.end.LARGE,end.end.Q)
    assert cap==3
    # Starting with -q <= 1+cap, the last pulse still leaving
    # another reverse step can be at most the third.
    reti = old['second']+(cap-2)*old['step']
    # Until selection only. Retain the nine clocks to enable an
    # old target, dropping the full own-service *budget* at the end.
    assert end.RESPONSE==3963+settle.OWN+9
    selected = old['second']+38*a.TICK+3963+9
    assert selected==reti-settle.OWN
    latest = latest_x-(settle.LAST-settle.PUBLICATION-selected)
    margin = a.START-latest
    assert (reti,selected,latest,margin)==(27177,26915,-1833,48)
    assert end.reverse(36,settle.LAST,settle.PUBLICATION)['maximum']==3
    after = a.bounds()
    return dict(lastNominalBy=latest_x,targetBeforeNominal=before,afterPenultimate=available,
                baseLag=lag,oldLead=cap,thirdReti=reti,thirdSelection=selected,lastOldPulseBy=latest,margin=margin,
                remainingAtRelease=[2,3],afterRelease=after,conditional=True,
                runHistory=False,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(bounds(),sort_keys=True))
