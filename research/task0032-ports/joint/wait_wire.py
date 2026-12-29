"""X44 #2995, actual arrival of byte three across the five remaining cuts."""
from itertools import permutations

from joint import wait_fault as fault

g = fault.g
phase = g.f.chain.phase
COMMON = g.f.chain.COMMON
B = tuple(x-2 for x in g.timer.heat.PROOF['off'][1])
O,R,READ = 85,82,33
STEP = 640
MAXIMUM = 3000
ORDERS = tuple(sorted(set(permutations('BO'+'R'*5))))


def costs(case,p):
    """The two alternative foreground rows from the checked terminal model."""
    assert case[:3] in (('broad',84,1),('broad',74,1))
    pc = g.Z
    assert (pc,p) in fault.faults.PAIRS and case[3][pc,p]==COMMON
    assert case[10][pc]=={0:625} and p not in case[5]
    (no,level),(off,cut) = g.timer.heat.variants(case,(pc,p))
    assert level is None and cut==int(p==fault.faults.BEFORE)
    assert B==(654,740,723,723) and (g.timer.O,phase.PERIOD)==(O,16384)
    assert tuple(x-2 for x in off[9])==B
    assert off[4][p]==case[4][p] and off[4][p][cut]==fault.LIMITS[p]+cut
    assert g.f.e_slots(p,0,7,cut)==cut
    assert all(not COMMON&phase.visible(event,1531) for event in (2,4))
    # No cut, or just before the cut: RX wins the first opportunity
    # (including before CLI). A and T are both at least 1179 here.
    t = case[1]+618
    assert t+no[4][p][0]+READ<1280
    assert t+no[4][p][1]+R<1179 and t+no[4][p][1]+2*R<1280
    if cut:
        assert t+off[4][p][0]<1179
    row = tuple(t+x for x in off[4][p])
    assert len(row)==7 and all(x<y for x,y in zip(row,row[1:]))
    assert len(ORDERS)==42 and row[-1]+max(B)+O+5*R<5*STEP<4096
    return row


def byte(n,extra):
    assert 1<=n<=7 and 0<=extra<=MAXIMUM
    return (n-1)*STEP+(extra if n>=3 else 0)


def prefixes(row,extra):
    """Until the first gap, permit all orders of at most one B and O."""
    worst = [0]*5
    failed = 0
    def visit(r,b,o,cost,mask):
        nonlocal failed
        if not mask:
            return
        tick = row[r+b+o]+r*R+cost*b+O*o
        if tick+READ>=byte(r+3,extra):
            failed |= mask
        else:
            worst[r] = max(worst[r],tick)
            if tick+R>=byte(r+2,extra):
                assert r<4
                visit(r+1,b,o,cost,mask)
        if not b:
            visit(r,1,o,cost,mask&phase.visible(2,tick))
        if not o:
            visit(r,b,1,cost,mask&phase.visible(4,tick))
    for mask,cost in zip(g.f.cost.geometry(),B,strict=True):
        visit(0,0,0,cost,mask&COMMON)
    return failed,worst


def orders(row,extra):
    """Independent enumeration with the original joint Timer0 phase mask."""
    failed = 0
    worst = [0]*5
    for order in ORDERS:
        for region,b in zip(g.f.cost.geometry(),B,strict=True):
            paid = read = 0
            seen = {'B':4096,'O':16384}
            for start,s in zip(row,order,strict=True):
                tick = start+paid
                if s in seen:
                    seen[s] = tick
                    paid += b if s=='B' else O
                    continue
                mask = COMMON&region&phase.mask(seen['B'],seen['O'])
                if not mask:
                    break
                if tick+READ>=(read+2)*STEP+extra:
                    failed |= mask
                    break
                worst[read] = max(worst[read],tick)
                read += 1
                if tick+R<read*STEP+(extra if read>=2 else 0):
                    break
                paid += R
            else:
                raise AssertionError(order)
    return failed,worst


def search(row):
    """Smallest extra lower bound on byte 3 with no new Timer1 until the gap."""
    def test(value):
        result = prefixes(row,value)
        assert result==orders(row,value)
        return result
    low,high = -1,MAXIMUM
    assert not test(high)[0]
    while low+1<high:
        mid = (low+high)//2
        if test(mid)[0]:
            low = mid
        else:
            high = mid
    bad,worst = test(high)
    assert not bad
    below = test(low)[0].bit_count() if high else 0
    assert not high or below>0
    # At every opening we also allowed immediate RX, hence the maximum
    # covers earlier B/O selections. A new T would have priority on a tie.
    floor = max(1179,1+max(worst))
    assert max(worst)<floor<2996
    return dict(extra=high,third=2*STEP+high,below=below,latestSelections=worst,
                timer=floor,tcnt1=2996-floor,agePlusCounter=5998-floor)


def audit(case):
    points = {}
    for pc,p in sorted(fault.faults.PAIRS):
        if pc!=g.Z:
            continue
        row = costs(case,p)
        points[hex(p)] = search(row)
    return points


def early(row,*,byte2=640,byte3=1280):
    """Sufficient no-B/O cutoff and T floor, even on nonregular reentry."""
    assert byte2>=STEP and byte3>=byte2+STEP
    due = (0,byte2,byte3,byte3+STEP,byte3+2*STEP)
    for i,own in enumerate(row[:3]):
        when = own+i*R
        if when+READ>=due[i+2]:
            return None
        if when+R<due[i+1]:
            return dict(count=i+1,firstAfter=when+1,end=when+R)
    return None


def alternatives(case):
    tx = case[1]
    result = {}
    rows = [costs(case,p) for pc,p in sorted(fault.faults.PAIRS) if pc==g.Z]
    for label,b2,b3,count,t in (('one',1496+tx,2136+tx,1,1414+tx),
                                ('two',640,1579+tx,2,1497+tx),
                                ('three',640,1447+tx,3,1580+tx)):
        # At PRE, RX1 wins before CLI. When only a single byte is
        # pending, the first gap can already fall in front of the cut.
        passed = [early(row,byte2=b2,byte3=b3) for row in rows]
        assert all(passed) and max(p['count'] for p in passed)==count
        assert max(p['firstAfter'] for p in passed)==t
        assert max(p['end'] for p in passed)==t-1+R
        later = COMMON&~phase.visible(4,t-1)&~phase.visible(2,t-1)
        assert later==COMMON&~(phase.mask(t-1,16384)|phase.mask(4096,t-1))
        assert later.bit_count()==10196-4*max(0,t-1532)
        result[label] = dict(second=b2,third=b3,timer=t,tcnt1=2996-t,
                             agePlusCounter=5998-t,phases=later.bit_count())
    return result
