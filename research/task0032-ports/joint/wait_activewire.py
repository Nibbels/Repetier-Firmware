"""X44 #2995, full foreground cuts at a long inner X. Deadlines from TX.

Use the same image and obligations as wait_activecut. The third completion
is a condition on arrivals, not an instruction to pace the transmitter.
"""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_activecut as cut

s,term = cut.s,cut.term
EARLY = 1179
STEP,R,READ = cut.FRAME,cut.R,cut.READ


def prices():
    assert s.fees()['any']==712
    assert cut.direct.fees()['any']==[718,719,795]
    assert term.cut.LOSS=={1:756,2:754,3:730}
    # Hotend only, without the separate bed lease condition.
    assert cut.direct.fees()['hotendZero'][2]==783
    return dict(zip(cut.REASONS,(712,718,719,795),strict=True),
                hotendLost=783,hotendLostBedValid=756,bedLost=754,bothLost=730)


def direct(pc,m):
    """Cover both choices of T1 floor, independently of the byte's phase in TX."""
    if pc not in (cut.SET,cut.CLI) or type(m) is not int or not 1150<=m<=(
            1297 if pc==cut.SET else 1380):
        raise ValueError('Bad direct shutdown')
    offset = s.offsets(pc)
    ticks = s.gap.TICKS[s.gap.P] if pc==cut.SET else term.TICKS
    assert (STEP,R,READ,term.O,term.B)==(640,82,33,85,(654,740,723,723))
    assert len(offset)==7 and offset[0]==0
    late = s.check(pc,m)
    assert late['timer']==m+offset[1]+R+1 and late['timer']<=1464
    # At most one additional Timer1. Terminal 3/5/6 disables itself.
    # Terminal 7: without T, three RX opportunities precede B/O.
    # Thus any required first T completes well before another match
    # on the old TOP. TOP = 3000 then exceeds the entire horizon.
    if pc==cut.SET:
        last = m+offset[2]+2*R
        assert last<1532 and last+R<3*STEP
        assert last+ticks<2*EARLY
    first = m+ticks+offset[1]
    assert first<1532
    # Before RX2, even T + RX1 costs at most 'second'. If B/O
    # can intervene, keep the separate one- and two-service costs.
    second = m+ticks+R+offset[2]
    grid = second>=1532
    if grid:
        second = m+ticks+R+max(offset[3]+max(term.B),offset[4]+term.B[0]+term.O)
    third = max(2*STEP,first+READ+1,second+READ+1-STEP)
    end = m+offset[-1]+ticks+740+4*R
    assert m+offset[5]+ticks+740+2*R+READ<third+2*STEP
    assert end<third+2*STEP and end<2996
    # If T alone cannot push RX2 into the B/O grid, only RX1 needs priority.
    floor = late["timer"] if grid else max(EARLY,m+1)
    assert (floor>m+offset[1]+R or second<1532) and end<late["third"]+2*STEP
    assert m+offset[5]+ticks+740+2*R+READ<late["third"]+2*STEP
    return dict(foreground=m,lateTimer=floor,lateThird=late["third"],
                earlyThird=third,gridBeforeSecond=grid,first=first,second=second,end=end)


def envelopes():
    out = {}
    for reason,price in prices().items():
        pc = cut.SET if reason=='settings' else cut.CLI
        for tx in ((74,84) if reason in cut.REASONS else (74,)):
            for kind in ('full','clock','unsplit'):
                tail = cut.TAILS[kind]
                row = direct(pc,tx+tail+price)
                # With no gaps on the wire, require x+1280 >= lateThird.
                # Express it as the maximum time in TX still unspent at x.
                remaining = 2*STEP-READ-1-tail-price
                assert row['lateThird']==2*STEP+max(0,tx-remaining)
                out[f'{reason}/{tx}/{kind}'] = dict(row,remaining=remaining)
    return out


def run(root,archive):
    if not __debug__:
        raise ValueError('Enable assertions')
    def inspect(g,start,ins,irq,*args):
        assert cut.linked(root,archive,g,start,ins,irq,*args)==cut.TAILS
        actual = s.gap.linked(g,start,ins,irq,archive=archive)
        assert actual['pressure']==227 and actual['top']==3000
        assert all((v-1)>=6 and v and v!=9 for v in (7,8))
    cut.resume.d.solo_tx_phase.run(root,archive,follow=inspect)
    for tx in (74,84):
        assert max(cut.before(tx)['shortWithOneA'].values())<EARLY
    assert 5998-EARLY+84+501+4==5408<cut.resume.d.ticks(0)
    return dict(archive=s.fault.m.ARCHIVE,earlyTimer=EARLY,rows=envelopes(),
                conditional=True,firstGapOnly=True,runHistory=False,
                unconditionalPairReduction=0,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print('WAIT_ACTIVEWIRE',json.dumps(run(*(Path(p).resolve() for p in sys.argv[1:])),sort_keys=True))
