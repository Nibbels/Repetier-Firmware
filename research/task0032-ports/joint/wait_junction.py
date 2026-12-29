"""X44. Join stationary release to the short histories across regular Z service."""
from pathlib import Path
import json
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from joint import wait_debt as debt, wait_pulse as pulse

e = debt.early
c,z = e.close,e.z
A,B,O,D,TX,GAP = e.A,e.B,e.O,e.D,e.TX,e.GAP
M = e.clamp.M16
EXCEPTION = -6220


def earlier_match(row,lag):
    """Minimum f if the next nominal comparison is M with no split."""
    return M-max(3000,row['sample']+lag+e.clamp.SKEW+128)-1


def single(rows,dp):
    """Exactly one intervening ordinary visit with no split."""
    assert dp['path']=='DP' and dp['entry']==16
    assert (dp['directionBy'],dp['previous'][0])==(-7048,-5113)
    slots = max(r['count'] for r in rows.values())+1
    assert slots==12 and B+GAP+163+e.clamp.SKEW<1000
    # At most D and P before M. A running B or O can already have
    # a follower at f. Reaching a third needs another whole period
    # after that follower, which cannot predate the running service.
    lag = GAP+2*(A+B+O)+(slots-6)*TX
    last = max(r['latest'] for r in rows.values())+lag
    assert (lag,last)==(2415,3255) and last<min(4096-B,16384-O)
    f = min(earlier_match(r,lag) for r in rows.values())
    assert f==-6848 and dp['directionBy']+D<f
    late = M-z.PERIOD
    assert late==-5962<dp['previous'][0]
    # At f, D has returned and P has not run. Neither B nor O can
    # be pending or active from their earlier grid points.
    grid,age = z.grid(),e.carry()
    assert f-grid['pwm'][-2]>age['pwm'] and f-grid['overflow']>age['overflow']
    assert late<grid['pwm'][-1]<M<min(grid['pwm'][-1]+4096,grid['overflow']+16384)
    wait = rows['readyWait']['own']
    assert EXCEPTION-wait<f
    ordinary = z.GAP+A+B+(slots-2)*TX
    assert ordinary==1657
    earliest = {name:earlier_match(r,ordinary) for name,r in rows.items()}
    assert earliest['wake']==-6090
    assert all(v==late for key,v in earliest.items() if key!='wake')
    # A pulse on the very call that completes wake-up costs more.
    # Both P and the later target pulse are strictly after f.
    foreground = -earliest['wake']-rows['wake']['own']-wait-2*e.s.PRICE['P']
    # Both B services are required in the original heater history.
    # Check the coarser 3500 suffix too, independent of B pricing.
    bridge = e.clamp.bridge
    assert foreground==3187<bridge.SUFFIXES[0]==3500 and bridge.GAPS[0]==31
    assert rows['wake']['sample']+ordinary-z.GAP+31+e.clamp.SKEW==2868<2872
    assert e.s.s.BMIN==232
    foreground -= 2*e.s.s.BMIN
    suffix,gap = bridge.SUFFIXES[1],bridge.GAPS[1]
    assert foreground==2723<suffix==2961 and gap==15
    short_lag = ordinary-z.GAP+gap
    final = rows['wake']['sample']+short_lag+e.clamp.SKEW
    assert final==2852<2872 and earlier_match(rows['wake'],short_lag)==late
    required = late-dp['directionBy']
    limit = c.bound(15)['latest']
    assert required-limit==37
    return dict(coarse=lag,last=last,oldest=f,ordinary=ordinary,earliest=earliest,
                foreground=foreground,lastProbe=final,match=late,
                required=required,available=limit,margin=required-limit)


def multiple(rows,dp):
    """f and t are the first two regular matches. Splits only add time."""
    first = max(r['first'] for r in rows.values())
    latest = min(r['last'] for r in rows.values())
    gap = max(r['gap'] for r in rows.values())
    shortest = min(r['own'] for r in rows.values())
    assert (first,latest,gap,shortest)==(168,430,600,888)
    # From the second early pair only its existence and its lag
    # after the first opening are needed for a short foreground gap.
    assert all(slots[-6]>155 and slots[-6]-slots[0]<=90
               for args in pulse.cases() for slots in [pulse.own(*args)[1]])
    until = e.s.SAMPLE['D']+1+42*e.TICK
    relative = GAP+first+until-z.PERIOD
    assert relative==373<latest and relative-until+D<0
    t = M-z.PERIOD
    first_at_t = max(t+B+z.GAP,EXCEPTION)+first
    # D already selected by f, or short gap before the f vector.
    early = z.GAP+first+until-z.PERIOD
    assert early==155
    short = t+early+B+90+1
    # Long gap ending with the choice of f. At least two full waits,
    # entry 16 and the target E service still precede time zero.
    long_end = EXCEPTION-2*shortest-rows['readyWait']['own']-e.s.PRICE['P']
    flag = long_end+first+until
    long = flag+B+gap+1
    latest_p = max(first_at_t,short,long)
    assert (first_at_t,short,long)==(-5208,-5293,-5248)
    margin = dp['previous'][0]-latest_p
    assert margin==95
    return dict(relative=relative,first=first_at_t,shortRelative=early,short=short,
                longEnd=long_end,longFlag=flag,long=long,pulse=latest_p,margin=margin)


def bounds():
    if not __debug__:
        raise ValueError('Use active assertions')
    rows = pulse.bounds()
    assert rows['readyWait']==e.shape()
    assert set(rows)=={'ready','readyWait','wake','wakeWait','start','pending'}
    assert (M,A,B,O,D,TX,GAP)==(-2961,231,423,111,183,84,381)
    paths = c.settle.bounds()['paths']
    dp, = [v for v in paths if v['path']=='DP']
    direct = c.bounds()['cases']
    assert len(direct)==len(paths)==4
    first = max(r['first'] for r in rows.values())
    simple = {}
    for p in paths:
        if p['path']=='D':
            m = e.s.MATCHES[p['entry']]
            latest = m-z.PERIOD+GAP+first
            simple[p['entry']] = p['previous'][0]-latest
    assert simple=={15:85,16:92}
    # Each call either pays the whole nominal request or retains
    # its complete balance. A correction-only call pays the rest.
    for top in range(1050,3001):
        paid,left = e.clamp.c.split(3000,top,False,False)
        assert paid+left==z.PERIOD
        if left:
            assert paid+e.clamp.c.split(left-1,left-1,False,False)[0]==z.PERIOD
    cases = sorted({(x['entry'],x['pending']) for x in paths})
    assert cases==[(15,3),(16,2),(16,3)]
    return dict(cases=cases,directMin=min(x['margin'] for x in direct),
                directionMargins=simple,one=single(rows,dp),several=multiple(rows,dp),
                correctionOnly=debt.bounds(),conditional=True,runHistory=False,
                physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(bounds(),sort_keys=True))
