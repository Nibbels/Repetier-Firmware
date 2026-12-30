"""X44 #2995, constrain a late COMPB with the phase of a repeated UDRE."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_activetail as tail, wait_activephase as phase

gap = tail.gap
FRAME,WRITE,AFTER = tail.FRAME,tail.WRITE,tail.AFTER


def span():
    rows = [(s,w,d) for s,w,d in tail.candidates() if s!='timer3']
    assert max(d for _,_,d in rows)==1934
    assert max(len(w) for _,w,_ in rows)<=5
    def latest(start,omit):
        return max(d for s,w,d in rows if s==start and omit not in w)-tail.START[start][0]
    assert (latest('P','B'),latest('free','B'),latest('free','A'))==(320,236,936)
    # From the last A-RETI after S, charge *all* own slots, both
    # RX and the B+O budget even when some services ran before A.
    late = max(tail.OWN[len(w)]+82*w.count('R')+850*int('B' in w)
               for _,w,_ in rows if 'A' in w)
    assert late==1021 and AFTER-late==1300
    return latest('free','A'),AFTER-late


def bounds(tx,r):
    """x in 1..tx, c = visible UDRE transfer, T+x-c positive with phase r."""
    if type(tx) is not int or tx not in (74,84) or type(r) is not int or not 0<=r<640:
        raise ValueError('Bad TX class or phase')
    assert (FRAME,WRITE,AFTER,phase.quiet.SPACING)==(640,42,2321,2470)
    # Without B after S, the greatest distance from c to RX is
    # max(320-42,236-1)+tx. Phase zero requires at least a full frame.
    needs_b = (r or FRAME)>max(320-WRITE,236-1)+tx
    # A between P and S implies free S and no later A. c>S, c<=P+682.
    cap = 936-1+tx
    y = cap-(cap-r)%FRAME
    assert 1<=y<=cap and y%FRAME==r
    latest = min(681+936,WRITE+FRAME+y-1)
    earlier = max(75+2470,75+121+AFTER)-latest
    return dict(needsB=needs_b,maxIfEarlierA=latest,nextA=min(earlier,1300))


def group(tx):
    rows = [bounds(tx,r) for r in range(FRAME)]
    assert rows[0]==dict(needsB=True,maxIfEarlierA=1321,nextA=1224)
    threshold = tx+501+392+204+1
    admitted = [r for r,v in enumerate(rows) if v['nextA']>=threshold]
    a,b = 126-tx,296+tx
    assert admitted==list(range(a+1))+list(range(b,640))
    must = [r for r,v in enumerate(rows) if v['needsB']]
    assert must==[0]+list(range(279+tx,640))
    for recent in (True,False):
        def open_at(t,sync):
            def ok(v):
                fg = gap.CAP[v][:4] if sync else gap.active.slow.openings(v,recent)
                return gap.schedules(fg,gap.SLOTS,tx,threshold,t,1904)['covered']
            return {v for v in gap.d.BED if not ok(v)}
        assert not open_at(1,True)
        floor = tx+(1018 if recent else 1039)
        assert not open_at(floor,False)
        assert open_at(1,False)==open_at(floor-1,False)=={gap.GATE}
    return dict(firstA=threshold,phases=[[0,a],[b,639]],needsB=[[0,0],[279+tx,639]],
                aligned=rows[0],unsyncedTimer=[tx+1018,tx+1039])


def check():
    if not __debug__:
        raise ValueError('Assertions required')
    assert span()==(936,1300)
    assert gap.phases(2129)['earliest']==1904
    # The previously checked no-B-after-S arm uses the original quiet bound.
    assert tail.heat(1723)['recent84']==1102
    return dict(tx84=group(84),tx74=group(74),firstGapOnly=True,conditional=True,
                physicalAcceptance=False,unconditionalPairReduction=0,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(check(),sort_keys=True))
