"""X44 #2995, broad fault transitions after a short return or a real wait."""
from joint import booking, faults, wait_grant as g

STEP = booking.STEP
SHORT = {g.WARM:281,STEP:364,0xe7f6:365,0xe802:359}
LIMITS = {faults.SET:712,faults.MOTION:589,faults.PRESSURE:597,faults.STOP:795,faults.BEFORE:795}


def linked(graph,start,ins,irq,*_):
    _,ticks = booking.prepare(graph,start,ins,irq)
    assert ticks==SHORT[STEP] and 512+2487==2999
    return dict(minAge=-2487,maxReturn=ticks)


def trial(case,split,key,old):
    pc,q = key
    assert case[0]=='broad' and case[2]==1 and key in faults.PAIRS
    assert case[3][key]==g.f.chain.COMMON
    assert case[10][pc]=={0:faults.TAIL[pc]} and 0<old<=faults.TAIL[pc]
    i = int(q==faults.BEFORE)
    assert case[4][q][i]==i+LIMITS[q]
    alt = (*case[:10],{pc:{0:old}},*case[11:])
    return faults.independent(g.timer.Proof({}).rectangles,alt,key,split,verify=True)


def audit(case,split,pairs):
    """Unchanged foreground. Never use a heatWait or a duty discount."""
    actual = {(int(p,16),int(q,16)) for p,q,n,curve in pairs if not curve}
    expected = faults.PAIRS - ({(STEP,faults.STOP)} if case[1]==74 else set())
    assert actual==expected and len(faults.PAIRS)==12
    a = 1100
    tx = case[1]
    result = []
    for pc,q in sorted(actual):
        key = pc,q
        before = q==faults.BEFORE
        maximum = (1531-82-1 if before else 1279-33)-tx-LIMITS[q]
        assert 0<maximum<faults.TAIL[pc]
        assert g.f.covered(trial(case,split,key,maximum),a,1)
        over = trial(case,split,key,maximum+1)
        bad = over[g.f.LIMIT,g.f.LIMIT].bit_count()
        assert bad==(4 if before else 10196)
        if pc!=g.Z:
            old = SHORT[pc]
            assert old<=maximum and g.f.covered(trial(case,split,key,old),a,1)
        else:
            # Even 618 still leaves some phases in the no-A, no-T
            # corner. Do not remove the pair from an actual wait.
            old = g.price(pc,'due')
            assert maximum<old and trial(case,split,key,old)[g.f.LIMIT,g.f.LIMIT]
        result.append([hex(pc),hex(q),old,maximum,bad])
    return result
