"""X44 #2995, COMPA just before the heater IN and no further A before STEP.

Use after progress, step_grant_entry, step_clock and step_retry on the
same image. Times refer to the first ready TX and the first RX gap.
"""
from functools import cache, partial
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import grant_clock, later_lease, ready_grid, step_retry

s = ready_grid.s
QUIET = s.pwmprice.tighten(s.pwmprice.timer.B[1])
# Upper bounds for time to de54 and for F1, by old hotend demand.
RETRY = ((153,510),(165,516))
# Maximum old work credited in the corresponding step_retry branch.
OLD = dict(zero=271,marked=255,age=212)


def prefix(ins,irq,duty):
    """Time the longest path to the first flag test before any synchronization."""
    from pwm_sample_state import edge_cycles
    target = irq['target']
    cost = partial(edge_cycles,ins,irq['cost'],target)
    @cache
    def latest(pc,stack):
        if pc in (0xe450,0xe454,0xdc16):
            return None
        if pc==0xde54:
            assert stack==(0xe47c,)
            return 0
        w,name,arg = ins[pc]
        assert name not in ('sei','icall','eicall','ijmp','eijmp','reti','out','rcall')
        q = pc+w
        if name=='call':
            edges = [(target(arg),stack+(q,))]
        elif name=='ret':
            edges = [(stack[-1],stack[:-1])]
        elif name in ('jmp','rjmp'):
            edges = [(target(arg),stack)]
        else:
            edges = [(q,stack)]
            if name.startswith('br'):
                edges.append((target(arg),stack))
            elif name in irq['SKIP']:
                edges.append((q+ins[q][0],stack))
        return max((cost((pc,),(p,))+n for p,st in edges if duty.get(pc,p)==p
                    and (n:=latest(p,st)) is not None),default=None)
    return latest(grant_clock.CLI,())


def linked(ins,irq):
    from pwm_sample_state import edge_cycles
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    assert grant_clock.linked(ins,irq)==[392,501,516]
    assert later_lease.latch(ins,irq)['latchedCLI']==109
    op = partial(grant_clock.late.op,ins)
    assert op(0xe604)==('call','0xdb4e') and op(0xe436)==('in','r10, 0x3f')
    path = (0xde54,0xde5a,0xde5e,0xde62,0xde64,0xde66)
    assert [op(p)[0] for p in path]==['sbic','lds','lds','std','st','sbic']
    assert op(path[0])==op(path[-1])==('sbic','0x18, 0')
    cost = partial(edge_cycles,ins,irq['cost'],irq['target'])
    assert sum(cost((a,),(b,)) for a,b in zip(path,path[1:]))==11
    # In grant_clock.price all prefixes reaching de54 have the same
    # return address and stale=False. The longest prefix can be joined
    # to every suffix allowed by the same gates. Hence total-prefix is
    # also a bound for the suffix on shorter arrivals.
    for duty,(start,total) in zip(grant_clock.DUTIES,RETRY,strict=True):
        assert prefix(ins,irq,duty)==start
        for free in grant_clock.FREE:
            gates = duty|free|grant_clock.SNAPS[2]|{0xd258:0xd25a,0xd1ec:0xd1f0}
            assert grant_clock.price(ins,irq,gates)==total
    return dict(first=[p for p,t in RETRY],suffix=[t-p for p,t in RETRY],
                latched=109,secondBy=14)


def cap(tx,old,residue):
    """Bound TX + old + F1 after subtracting the first two maxima."""
    assert tx in (74,84) and 0<=old<=386 and 0<=residue<64
    # Allow the entire first test through three clocks after the start
    # of the second, including both endpoints. The missing time from
    # TX, old and the prefix together must cover the modular distance.
    def delay(start):
        return min((tx+old+start+j-residue)%64 for j in range(15))
    return max(501,*(total-delay(start) for start,total in RETRY))


def residue_mask(r):
    # Bit p-1 represents the next overflow at p clocks after TX.
    assert 0<=r<64
    return (((1<<16384)-1)//((1<<64)-1)) << ((r-1)%64)


def earliest():
    """A returned immediately before IN. Count B/O/R from the first NOP."""
    assert QUIET==(582,691,651,651) and (s.O,s.R)==(85,82)
    assert s.later.AFTER==2321 and len(s.B)==4
    # An A at IN and all following work through the grant fit within
    # the shared-overflow horizon, even with a full B before the grant.
    assert 231+1+196+177+max(s.B)+2*s.R+84+386+516 < 8192
    assert 691+12501*256+8192 < 65536*256
    # Three RX alone are impossible. The no-B case costs O and two R.
    assert 177+3*s.R+84 < 3*s.BYTE-s.LONG_RX
    after = 177+max(max(QUIET)+2*s.R,QUIET[0]+s.O+s.R,s.O+2*s.R)
    assert after==1032
    return s.later.AFTER-(1+170+after)


def obstruction(tx):
    """Independent five-clock boundary calculation, before phase enumeration."""
    assert tx in (74,84)
    low = earliest()
    assert low==1118
    # The unrefined frontier is 1123 for 84 and 1113 for 74.
    if tx==74:
        return []
    # More than 511 clocks of effective foreground cost requires a
    # second test on the 516 path and at most four missing clocks.
    start,total = RETRY[1]
    assert RETRY[0][1]<=511 and total==516
    first = tx+OLD['zero']+start-4
    last = tx+OLD['zero']+start+14
    assert 1122-10*64 < first <= last < low-9*64
    return [first,last]


def qualify(proof,case,split,*,verify=True):
    """Check all common phases, retaining the full 1523-clock backlog class."""
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    name,tx,first = case[:3]
    assert name=='recent' and tx in (74,84) and first==1
    assert case[3][step_retry.KEY]==ready_grid.COMMON
    # A previous B with sync limits the grant to 392. A heater failure
    # at entry limits it to 109. Neither can leave an outstanding point.
    run = partial(step_retry.requirements,proof,case,split,verify=verify)
    assert not any(run(392).values())
    rows = {fg:run(fg) for fg in range(501,517)}
    assert all(not data['long'] and not data['flag'] for data in rows.values())
    def worst(data):
        return max(x+1 for d in data.values() for x,y in d)
    assert worst(rows[516])==1123-(84-tx)
    assert worst(rows[511])<=earliest()
    assert all(x<earliest() for kind,d in rows[516].items() if kind!='zero' for x,y in d)
    # Intersect the actual TOV3 positions with the latest possible A
    # flag, leaving its selection arbitrarily later. No T1 floor.
    latest = 0
    curves = {}
    for kind,old in OLD.items():
        curves[kind] = [cap(tx,old,r) for r in range(64)]
        for r,fg in enumerate(curves[kind]):
            mask = residue_mask(r)
            for (x,y),bits in rows[fg][kind].items():
                assert x<step_retry.front.LIMIT
                if bits & mask:
                    latest = max(latest,x-((x-r)%64))
    assert latest==1110-(84-tx) and latest<earliest()
    return dict(priorA=dict(earliestFlag=earliest(),requiredFlag=latest+1,
                            requiredSelection=worst(rows[516]),wrap=obstruction(tx)),
                tx=tx,open=0,phases=ready_grid.COMMON.bit_count(),caps=curves,
                conditional=True,firstGapOnly=True,releaseProof=False)
