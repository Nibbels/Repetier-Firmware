"""X44 #2995. Use the preceding UART selection to bound old Timer0 work."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxforkrank as rank

PINS={'FORKRANK':'a33e69aec5489ce696f7cb567e3f7c5c07c0a301415a6daed33ddb12311f8e3d',
      'FORKGRID':rank.PINS['FORKGRID']}
A,GAP,READ=rank.prev.pulse.PULSE,rank.rx.GAP,rank.v.READ
LIMIT,FRAME=rank.prev.rank(0),rank.v.FRAME
UNTIL=LIMIT-READ


def bound(first,t,calendar,wide):
    """For rank zero only. No timing observation enters either argument.

    If the preceding byte has already been read, a pending or active
    Timer0 service from before its arrival cannot still block RX at t.
    If some newer Timer0 service remains at t, start charging at the
    latest such flag. At least one was pending or active continuously.
    """
    if first>t or (t-first)%FRAME or FRAME+UNTIL+A>=GAP:
        raise ValueError('Bad byte position or selection spacing')
    if first==t:
        return None
    trimmed=tuple([r for r in group if r[1]>=t-FRAME] for group in calendar)
    n,fee,left=rank.budget(t,0,trimmed,wide)
    base=rank.s.TX+A+READ
    assert left==LIMIT-rank.s.TX-READ-fee
    direct=base+fee+wide[n+1]
    if direct<=LIMIT:
        return ['previous',0,n,fee,direct]
    # Require all flags in the entire possible wait to be old. Even a
    # future flag excluded by budget() needs a separate argument here.
    flags=[(f,c) for seq in trimmed for _,f,c in seq if f<=t+UNTIL]
    start=max(f for f,_ in flags)
    if start>=t:
        return None
    assert t-FRAME<=start and len(flags)==n and sum(c for f,c in flags)==fee
    # The preceding RX selection must precede or tie start in the
    # active case. Thus removed flags also cannot interfere from start.
    absent=base+wide[1]
    active=direct-(t-start)
    return ['pending',t-start,n,fee,max(active,absent)]


def branch(data,windows,wide):
    reduced=[]
    remaining=[]
    for group,window in zip(data['groups'],windows,strict=True):
        n,z,_,items=group
        a,b,first,last=window[:4]
        assert (n,z)==(a,b)
        calendar=rank.grid.calendar(first-max(rank.SERVICE),last+UNTIL)
        for i,t,count,fee,off,full in items:
            assert first+i*FRAME==t<=last
            assert rank.budget(t,0,calendar,wide)==(count,fee,full+A)
            assert off+rank.prev.pulse.OFF==full+A and full<wide[count+1]
            price=bound(first,t,calendar,wide)
            if price and price[-1]<=LIMIT:
                reduced.append([n,i,t,*price])
            else:
                remaining.append([n,i,t,off<wide[count+1]])
    assert len(reduced)+len(remaining)==data['anyA']
    # Observations are attached only after all mathematical decisions.
    times={r[2] for r in remaining}
    hits=[r for r in data['observedA'] if r[2] in times]
    return dict(reduced=reduced,remaining=remaining,off=sum(r[-1] for r in remaining),
                observedRemaining=hits,peak=max(r[-1] for r in reduced))


def run(*inputs):
    result,clock=rank.prior.load(PINS,inputs)
    assert len(inputs)==2 and not result['rxProof'] and result['conditional']
    assert (rank.s.TX,A,READ,GAP,FRAME)==(84,231,33,2470,640)
    wide=result['wide']
    assert wide==[555,557,558,734,791,793] and clock['through']==rank.grid.END
    rows={ms:branch(data,clock['branches'][ms]['windows'],wide)
          for ms,data in result['branches'].items()}
    assert set(rows)=={'0','200','275','500'}
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                rxProof=False,branches=rows)


if __name__=='__main__':
    print('WAIT_RXFORKEARLY',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
