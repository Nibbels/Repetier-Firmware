"""X44 #2995, sufficient COMPA distances across all regular return sites."""
from joint import wait_short as short, wait_window as window

g = window.g
STEP = window.fault.STEP
Z = g.Z
SITES = short.SITES


def quiet(case,split):
    """Use a free Timer3 sample only at the CLI. Keep B unrestricted."""
    checked = g.grant_clock.restrict(case)
    out = {}
    for pc in SITES:
        key = pc,g.CLI
        foreground = g.configure(checked,key,'quiet')
        stage = short.OTHER if pc==g.WARM else short.NO_CLOCK
        result = g.replay(foreground,split,key,stage)
        assert window.latest(result,at=1)==(1 if pc==g.WARM else
                                           case[1]+(1011 if pc==short.REST else 1005))
        out[hex(pc)] = result
    return out


def options(key,curve,grant,shorter,extra):
    pc,q = key
    if not curve:
        assert key in g.faults.PAIRS
        return [] if pc==Z else [[1100,1]]
    p,f = hex(pc),hex(q)
    if short.eligible(key):
        current = shorter[p][f]
        assert short.union(curve,current)==current
        return current
    if (pc not in SITES and pc!=Z) or q not in short.EXTERNAL:
        return curve
    stage = 'quietDue' if pc==Z else short.OTHER if pc==g.WARM else short.NO_CLOCK
    result = short.union(curve,grant[p][f][stage])
    if extra and pc in SITES and q==g.CLI:
        result = short.union(result,extra[p])
    return result


def summarize(offers,step_t,z_t):
    """Each floor covers the whole pair, including the original open mask."""
    need = {}
    for (pc,q),points in offers.items():
        t = z_t if pc==Z else step_t if (pc,q)==(STEP,g.CLI) else 1
        a = window.latest(points,at=t)
        assert a is not None
        need[pc,q] = a
    sites = {hex(pc):max(v for k,v in need.items() if k[0]==pc)
             for pc in sorted({p for p,q in need})}
    a = max(need.values())
    direct = max(v for (pc,q),v in need.items() if pc not in (window.NOP,Z))
    return dict(pairs=len(need),bySite=sites,stepT=step_t,waitT=z_t,firstA=a,
                ticks=window.c.min_ticks(a),directA=direct,directTicks=window.c.min_ticks(direct),
                critical=[[hex(pc),hex(q)] for (pc,q),v in sorted(need.items()) if v==a])


def table(case,split,m,grant,shorter,window_row):
    assert list(case[:3])==m['model']==grant['model']==shorter['model']==window_row['model']
    name,tx,_ = case[:3]
    base = window.pairs(m['regular'])
    assert window_row['prior']==m['regular']['open']
    exceptions = {(int(p,16),int(q,16)) for p,q in window_row['remaining']}
    assert exceptions=={k for k,(_,c) in base.items() if k[0]==Z and not c}
    dropped = {k for k,(_,c) in base.items() if not c and k[0]!=Z}
    assert [len(dropped),sum(base[k][0] for k in dropped)]==window_row['direct']
    extra = quiet(case,split)
    def offers(add):
        return {k:options(k,c,grant['prices'],shorter['prices'],add)
                for k,(_,c) in base.items() if k not in exceptions}
    initial = offers(None)
    normal = summarize(initial,1,1179)
    assert all(v<=window_row['bySite'][k] for k,v in normal['bySite'].items())
    assert normal['firstA']==tx+(1257 if name=='broad' else 1236)
    assert normal['critical']==[[hex(STEP),hex(g.CLI)]]
    improved = offers(extra)
    t = tx+(1008 if name=='broad' else 987)
    regular = summarize(improved,t,1179)
    assert regular['firstA']==1095+tx and regular['ticks']==19
    assert regular['critical']==[[hex(Z),hex(g.CLI)]]
    slow = summarize(improved,t,1496)
    assert slow['firstA']<=1100 and slow['ticks']<=18
    assert all(s['pairs']+len(exceptions)==len(base) for s in (normal,regular,slow))
    return dict(model=m['model'],short=normal,quiet=regular,later=slow,extra=extra,
                excluded=window_row['remaining'])


def rows(data,report,grant,shorter,windows):
    cases,split,_ = data
    models = [m for m in report['models'] if m['model'][2]==1]
    result = [table(cases[tuple(m['model'])][0],split,m,g,s,w)
              for m,g,s,w in zip(models,grant['rows'],shorter['rows'],windows,strict=True)]
    assert len(result)==4
    return result
