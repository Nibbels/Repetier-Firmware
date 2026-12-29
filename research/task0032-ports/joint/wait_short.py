"""X44 #2995, shorter old Timer1 returns outside the heater and fault tables.

Use after wait_grant.linked, on the same input cases and progress report.
The new alternatives get no shared discount with the next Timer1.
"""
from joint import ages, later, wait_counter, wait_grant as g

REST,LONG,WARM = g.later_again.RESUME,g.later_again.LONG,g.WARM
SITES = (REST,LONG,WARM)
EXTERNAL = (g.CLI,g.PRE,*g.OFF)
NO_CLOCK,SETTLED,OTHER = 'noClock','settled','noWarm'
PROFILES = {'prices':(NO_CLOCK,OTHER),'warm':(NO_CLOCK,NO_CLOCK),
            'settled':(SETTLED,SETTLED),'settledNoWarm':(SETTLED,OTHER)}


def union(*curves):
    """Minimal sufficient points for any one of the supplied proofs."""
    result = []
    for a,t in sorted(point for curve in curves for point in map(tuple,curve)):
        assert 1<=a<=g.f.LIMIT and 1<=t<=g.f.LIMIT
        if not result or t<result[-1][1]:
            result.append([a,t])
    return result


def eligible(key):
    pc,q = key
    return pc in SITES and q not in EXTERNAL and key not in g.faults.PAIRS


def replay(case,split,key,stage):
    pc,_ = key
    assert eligible(key) and stage in (NO_CLOCK,SETTLED,OTHER)
    assert case[2]==1 and case[10][pc]=={0:g.OLD[pc]}
    old = g.price(pc,stage)
    assert 0<old<g.OLD[pc] and case[3][key] and not case[3][key]&~g.f.chain.COMMON
    alt = (*case[:10],case[10]|{pc:{0:old}},*case[11:])
    bad = g.faults.independent(g.timer.Proof({}).rectangles,alt,key,split,verify=True)
    assert all(v and not v&~case[3][key] for v in bad.values())
    points = g.f.sufficient(g.f.corners(bad))
    for a,t in points:
        assert g.f.covered(bad,a,t)
        if a>1:
            assert not g.f.covered(bad,a-1,t)
        if t>1:
            assert not g.f.covered(bad,a,t-1)
    return points


def summary(prices):
    pairs = [(p,q,1,c) for p,items in prices.items() for q,c in items.items()]
    joint = ages.envelope(pairs)
    a, = [x for x,t in joint if t==1]
    direct = sum(c==[[1,1]] for _,_,_,c in pairs)
    critical = [[p,q] for p,q,_,c in pairs if a>1 and [a,1] in c]
    assert a==1 or critical
    return dict(pairs=len(pairs),direct=direct,curve=joint,earliestA=a,
                maxAge=later.AFTER-a if a>1 else None,ticks=wait_counter.min_ticks(a),
                critical=critical)


def table(case,split,model):
    name,tx,first = key = case[:3]
    assert name in ('recent','broad') and tx in (74,84) and first==1
    original = {}
    out = {stage:{} for stage in PROFILES}
    for p,q,n,curve in model['timerBounds']['byPair']:
        pair = pc,fg = int(p,16),int(q,16)
        if not eligible(pair):
            continue
        assert p==hex(pc) and q==hex(fg) and q not in original.get(p,{})
        assert 0<n<=case[3][pair].bit_count() and curve and union(curve)==curve
        original.setdefault(p,{})[q] = curve
        # The same two replays serve both warm-up alternatives outside
        # retireFront. A settled comparison also skips the clock probe.
        skipped = union(curve,replay(case,split,pair,NO_CLOCK))
        equal = union(skipped,replay(case,split,pair,SETTLED))
        choices = {NO_CLOCK:skipped,SETTLED:equal}
        if pc==WARM:
            choices[OTHER] = union(curve,replay(case,split,pair,OTHER))
        for mode,(normal,retire) in PROFILES.items():
            current = choices[retire if pc==WARM else normal]
            out[mode].setdefault(p,{})[q] = current
    expected = (31,29,21) if name=='broad' else (25,25,17)
    assert tuple(len(original[hex(pc)]) for pc in SITES)==expected
    checks = {mode:summary(items) for mode,items in dict(previous=original,**out).items()}
    assert checks['previous']['earliestA']==tx+(1301 if name=='broad' else 1251)
    for mode in ('prices','warm'):
        assert checks[mode]['earliestA']==tx+996
        assert checks[mode]['critical']==[['0xe7f6','0x93aa']]
    for mode,gap in (('settled',288),('settledNoWarm',284)):
        assert checks[mode]['earliestA']==(tx+gap if name=='broad' else 1)
    return dict(model=list(key),summary=checks,**out)


def rows(data,report):
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    cases,split,_ = data
    result = []
    for model in report['models']:
        key = tuple(model['model'])
        if key[2]!=1:
            continue
        case,_ = cases[key]
        assert case[:3]==key
        result.append(table(case,split,model['regular']))
    assert sorted(r['model'] for r in result)==[
        [name,tx,1] for name in ('broad','recent') for tx in (74,84)]
    return dict(rows=result,conditional=True,releaseProof=False)
