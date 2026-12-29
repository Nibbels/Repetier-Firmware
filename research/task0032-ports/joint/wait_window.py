"""X44 #2995, one service condition per site for a TX in a real Z wait."""
from joint import wait_counter as c, wait_deadline as d, wait_fault as fault, wait_grant as g
from joint import wait_resume

NOP,CLI = 0xec24,g.Z
HEAT = (g.PRE,g.CLI)
REST = (0xe7f6,0xe802)
COMMON = g.f.chain.COMMON.bit_count()


def latest(curve,*,at):
    """Minimum sufficient A at T=at, or None when no point applies."""
    return min((a for a,t in curve if t<=at),default=None)


def pulse(gap=1179):
    """Direct upper clocks at the grant. Include the POP after the first RX."""
    assert 84+625<gap
    z = d.bound(gap)
    first,second = 84+618+392,84+618+394+82
    assert 0<first<second<gap<=1532
    assert first+33<1280 and second+33<1920 and second+82<1280
    assert 84+625+1+82+179<=g.horizon()['lastTest']<gap
    assert d.age_limit(z['tx'],gap)==3002 and z['tx']==2996-gap
    return dict(earliest=gap,firstRead=first+33,secondRead=second+33,
                secondReturn=second+82,tcnt1=z['tx'],agePlusCounter=5998-gap,
                timer0Steps=c.min_ticks(gap))


def prefix(results):
    """An earlier A buys the NOP unconditionally within the warm prefix.
    For the CLI use the short RX class and a bounded first counter.
    """
    for branch in ('pulse','noPulse'):
        assert results[hex(NOP)][branch]['warm']['nextA']>=86
    limit = pulse()
    values = {}
    for branch in ('pulse','noPulse'):
        row = results[hex(CLI)][branch]['noBO']
        # Any A from FIRST. No B/O, but a Timer3 may already have won.
        for service in ('noBO','noBOT3','backlog'):
            r = results[hex(CLI)][branch][service]
            count = 201+r['fromFirst']
            assert count<=limit['tcnt1']
            values[branch+service] = dict(counter=count,afterA=r['nextA'],
                afterLateA=r['nextAFromEC14'],sufficient=r['nextA']>=limit['earliest'])
        assert row['nextAFromEC14']>=limit['earliest']
    return values


def pairs(model):
    items = model['timerBounds']['byPair']
    result = {(int(p,16),int(q,16)):(n,curve) for p,q,n,curve in items}
    assert len(items)==len(result) and model['open']==[len(items),sum(n for n,curve in result.values())]
    assert all(1<=n<=COMMON for n,curve in result.values())
    return result


def floors(original,prices,*,t,stage=None):
    """Union proofs only within one pair. No addition of overlapping counts."""
    out = {}
    for (pc,q),(n,curve) in original.items():
        local = prices.get(hex(pc),{}).get(hex(q),{})
        alternatives = list(curve)
        if stage in local:
            alternatives.extend(local[stage])
        out[pc,q] = latest(alternatives,at=t)
    return out


def evaluate(model,grant,checks,queue):
    name,tx,_ = model['model']
    assert grant['model']==model['model']==queue['model']
    r = model['regular']
    base = pairs(r)
    price = grant['prices']
    faults = {(int(p,16),int(q,16)) for p,q,*_ in checks}
    assert faults=={key for key,(_,curve) in base.items() if not curve}
    assert len(checks)==len(faults)
    for p,q,old,maximum,_ in checks:
        if int(p,16)!=CLI:
            assert old==fault.SHORT[int(p,16)]<=maximum
        else:
            assert old==618>maximum
    # EC24 and EC26 are the only addresses eliminated by normal admission.
    both = {k for k in base if k[0] in (NOP,CLI)}
    other = {k for k in base if k not in both}
    def count(keys):
        return [len(keys),sum(base[k][0] for k in keys)]
    assert count(other)==queue['regular']['queue'] and count(both)==queue['regular']['removed']
    # Common margins. A at the NOP can be substantially earlier.
    needed = {}
    for pc in sorted({p for p,q in base}):
        pts = {k:v for k,v in base.items() if k[0]==pc and k not in faults}
        if not pts:
            continue
        def need(t,stage=None):
            limits = list(floors(pts,price,t=t,stage=stage).values())
            if None in limits:
                return None
            return max(limits)
        if pc==CLI:
            value = need(1179,'quietDue')
            assert value==1179-(84-tx)
            assert need(d.limits()[name]['earliest'])<=d.limits()[name]['earliest']
        elif pc==NOP:
            value = need(1)
            assert value==tx+2
        elif pc==g.WARM:
            value = need(1,'noWarm')
            assert need(1340)<=1409
        elif pc in REST:
            value = need(1,'noClock')
            assert need(1,'quiet')<=1409
            for a in (1409,1537):
                t = wait_resume.limits()[hex(pc)][name+str(a)]['earliest']
                assert need(t)<=a
        else:
            value = need(1)
        assert value is not None and value<=1409
        needed[hex(pc)] = value
    # For a broad fault outside EC26 the independent replay at A=1100
    # supplies an additional floor for that site, even when the ordinary
    # pairs pass at a smaller A.
    for pc,q in faults:
        if pc!=CLI:
            needed[hex(pc)] = max(needed.get(hex(pc),1),1100)
    def unresolved(a,stage=None):
        low = floors(base,price,t=1,stage=stage)
        return {k for k,x in low.items() if x is None or x>a}
    ordinary = unresolved(1409)
    assert ordinary==faults|{k for k in base if k[0] in g.SITES and
        (k[1] in HEAT or (k[1] in g.OFF and k[0] in (CLI,g.WARM))) and
        latest(base[k][1],at=1) not in range(1,1410)}
    # Apply the two non-Z short paths only at those addresses. The
    # matching fault conditions are separate from regular grant cases.
    rest = unresolved(1409,'noClock')
    warm = unresolved(1409,'noWarm')
    closed = {k for k in ordinary-rest if k[0] in REST}
    closed |= {k for k in ordinary-warm if k[0]==g.WARM}
    openAfter = ordinary-closed
    assert openAfter==faults|{k for k in ordinary if k[0]==CLI}
    normal = openAfter-both
    actual = openAfter-{k for k in both if k not in faults}
    short = {k for k in faults if k[0]!=CLI}
    assert normal==short and actual==faults
    assert not normal-short and actual-short=={k for k in faults if k[0]==CLI}
    assert all(k in ordinary for k in short)
    # Two local ways to cover every non-fault at EC26.
    paid = d.limits()[name]['earliest']
    for k in both:
        if k in faults or k[0]==NOP:
            continue
        assert latest(base[k][1],at=paid)<=paid
        quiet = floors({k:base[k]},price,t=1179,stage='quietDue')[k]
        assert quiet<=1179
    return dict(model=model['model'],prior=r['open'],bySite=needed,from1409=count(ordinary),
                plusShort=count(openAfter),direct=count(normal),waiting=count(actual),
                directAndFaultBounds=count(normal-short),waitingAndFaultBounds=count(actual-short),
                remaining=[[hex(p),hex(q)] for p,q in sorted(actual-short)])


def combine(report,grant,checks,queue):
    models = [m for m in report['models'] if m['model'][2]==1]
    result = []
    for m,prices,row in zip(models,grant['rows'],queue['models'],strict=True):
        name,tx,first = m['model']
        r = evaluate(m,prices,checks[str(tx)] if name=='broad' else [],row)
        assert r['directAndFaultBounds']==[0,0]
        assert r['waitingAndFaultBounds']==([0,0] if name=='recent' else [5,5*COMMON])
        result.append(r)
    assert len(result)==4
    return result


def residual(case,split):
    """Actual wait at EC26. Reopen all phases, including prior successes."""
    assert case[:3] in (('broad',84,1),('broad',74,1))
    result = {}
    for key in sorted(fault.faults.PAIRS):
        pc,q = key
        if pc!=CLI:
            continue
        bad = fault.trial(case,split,key,618)
        mask = 0
        for (a,t),bits in bad.items():
            if a>=1179 and t>=1179:
                mask |= bits
        assert mask and not mask&~g.f.chain.COMMON
        expected = 362-4*(84-case[1]) if q==fault.faults.BEFORE else COMMON
        assert mask.bit_count()==expected
        result[hex(q)] = expected
    assert len(result)==5
    return dict(byForeground=result,remaining=[len(result),sum(result.values())])
