"""X44. Necessary TX starts around the pulse-free compare preceding the grant."""
from argparse import ArgumentParser
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_phase as phase, wait_zbound as z

origin = phase.origin
F,RX,TX,STORE = origin.FRAME,origin.RX,origin.TX,origin.WRITE
G,B = origin.OPEN,origin.B
EARLY,LATE = phase.EARLY,phase.LATE
S = range(-489,-485)
X = range(1,33)
CUT = -3200
MATCH = 40-z.PERIOD
BMIN,BMAX = 232,423
OWN = 1040
A = 231
FOLLOW = 3  # held character, then two writing TX selections
NEEDED = 5  # two older shifts, then s-1280, s-640, s


def timer():
    """Assume the compare has no outstanding A/B/O service ahead of it."""
    assert (MATCH,F,RX,TX,STORE,G,B)==(-2961,640,82,74,42,5,-1280)
    assert (EARLY,LATE)==(-1785,-1720)
    t = MATCH+max(RX,TX)+G
    opens = z.slots(0)
    # An E flag already observed at the test must win by the extra
    # opening. For a first E selection at a normal opening bound the
    # earlier UART services without assuming which of RX or TX won.
    assert t+z.slots(2)[3]+3*RX<EARLY
    span = opens[-1]-opens[0]+(len(opens)-1)*RX
    rx = 3+1+span//F
    assert span==1005 and rx==5 and span<2*F
    # First TX can fill UDR, second after a shift even immediately.
    # A fourth selection needs two more frame times after that.
    tx = 2+span//F
    last = t+opens[-1]+rx*RX+tx*TX
    assert last==-1810<EARLY
    # With E following the old RETI, the whole delay from the match
    # (including selection lag) is at most 200. No B can enter either.
    reti = LATE-1
    delay = reti-(MATCH+OWN)
    tail = OWN-opens[-1]
    assert delay==200 and tail==608 and reti<B and delay<z.latest(0)
    return dict(selected=t,span=span,rx=rx,tx=tx,last=last,reti=reti,
                room=delay,firstLast=MATCH+opens[-1],lastOpen=reti-tail)


def forced(s,x,*,bmax=BMAX):
    """No later ends than r-640*i. An earlier N20 is allowed."""
    if type(s) is not int or s not in S or type(x) is not int or x not in X or bmax<BMIN:
        raise ValueError('Uncovered UART phase or PWM price')
    row = timer()
    r = s+x
    assert r-4*F<MATCH and r-2*F<EARLY+A
    # The first three slots are sufficient to clear all completed
    # through R5. R4/R3 are thus both done before B, even if delayed
    # until A returns. Allow both R2 and R1 to precede a ready TX.
    drained = LATE+A+2*(G+RX)
    assert drained<B
    last_tx = max(B+RX+G+bmax,s-F)+2*(G+RX)+G
    # An idle start at s-F would require a TX during the mandatory B
    # priority interval. Otherwise the predecessor starts at s-2F.
    v = s-2*F
    assert B<s-F-STORE<B+BMIN
    # If the predecessor of v had started by CUT+F, UDR would be
    # free for at least the last two openings. The supposed idle write
    # for v is after the timer. At most one RX fits before that write.
    assert row['lastOpen']<v-STORE<EARLY
    allowed = v-STORE-1-(MATCH+OWN)
    assert 0<=allowed<2*RX
    assert MATCH+z.slots(0)[-2]>CUT+F
    # A shift p in (CUT+F,v-F] preceded only by a shift <= CUT must
    # also be an idle write. It lies inside Timer1, but UDR has been
    # ready since before the match. At most one RX may precede TX.
    first_bad = CUT+F-STORE
    assert row['selected']<first_bad<v-F-STORE<MATCH+OWN
    assert row['room']-TX<2*RX
    second = row['selected']+z.slots(0)[1]+RX
    assert second==-2626<first_bad
    return dict(drained=drained,latestTx=last_tx,first=v,second=s-F,third=s,
                lastIdle=v-STORE,room=allowed,nestedBy=second,
                excludedIdle=last_tx<s-STORE)


def paced(j,s,x):
    """N21 starts exactly one frame after ACK16 ends, even if N20 was earlier."""
    if type(j) is not int or not 0<=j<22:
        raise ValueError('Expected a byte position in one G1')
    row = forced(s,x)
    assert row['excludedIdle']
    lf_start = s+x-(j+2)*F
    if j<2:
        assert row['first']-F<lf_start<row['second'] and lf_start!=row['first']
        return 'spacing'
    if j==2:
        assert row['first']-2*F<lf_start<=CUT+F
        return 'predecessor'
    assert lf_start<=CUT
    return 'length'


def check():
    if not __debug__:
        raise ValueError('Active assertions required')
    rows = [forced(s,x) for s in S for x in X]
    assert all(r['excludedIdle'] for r in rows)
    reasons = [paced(j,s,x) for s in S for x in X for j in range(22)]
    counts = {k:reasons.count(k) for k in sorted(set(reasons))}
    assert counts==dict(spacing=256,predecessor=128,length=2432)
    assert NEEDED+FOLLOW==len(b'ok 17\r\n')+1
    return dict(timer=timer(),phases=len(rows),credit=counts,starts=NEEDED,follow=FOLLOW,
                cut=CUT,latestTx=max(row['latestTx'] for row in rows),
                conditional=True,runHistory=False,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    ArgumentParser(description=__doc__).parse_args()
    print(json.dumps(check(),sort_keys=True))
