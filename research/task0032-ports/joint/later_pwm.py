"""X44 #2995, bound the next B and A together when B preceded the last A."""
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import later_order as order

later,again = order.later,order.later_again
phase = later.recheck.cache.paths.chain.phase
WAIT = 0xec26
HEAT = 0xe438
KEY = [hex(WAIT),hex(HEAT)]


def linked(g,ins,irq):
    blocked = irq['admission_blocked_states'](g,ins)
    nodes = set(g)
    for p in range(0xec1a,WAIT,2):
        matches = [u for u in g if u[0]==p]
        assert matches and ins[p][1]==('sei' if p==0xec1a else 'nop')
        for u in matches:
            v, = g[u]
            assert v[0]==p+2
            if p>=0xec1c:
                assert v not in blocked
        if p>=0xec1c:
            assert {v[0] for u in matches for v in g.pred[u]}=={p-2}
    assert {v[0] for u in nodes if u[0]==WAIT for v in g.pred[u]}=={WAIT-2}
    assert irq['cost']('nop')==1 and later.PREFIX[WAIT]==(693,10)
    return 4


def deadline(price,top,own,openings):
    assert price in (74,84) and own==693 and openings==4
    before = later.WRITE+later.BYTE-1
    r = (top+price-1)//later.BYTE
    assert 0<top<=2217 and r<=3
    # If the first of four openings is early, or the last A still
    # runs there or later, include the whole remaining suffix.
    early = before-(75+order.B_MIN+121)+openings+87+3*82+111
    # Otherwise TX is mandatory. Only O and three RX have priority.
    # A Timer3 selection after A and before the four slots would
    # leave no RX outstanding and force four more byte completions.
    assert 111+own+87+3*82+price < 1+3*later.BYTE
    mandatory = own+87+3*82
    assert (early,mandatory)==(701,1026)
    return later.AFTER-max(early,mandatory),4097-top


def qualify(case,split,peer):
    assert tuple(peer['model'])==case[:3] and case[0]=='recent' and case[2]==1
    site = peer['sites'][KEY[0]]
    trace = peer['offerBounds'][KEY[0]]['lastWithA']
    a,b = deadline(case[1],trace['maxElapsed'],site['own'],4)
    phases = case[3][WAIT,HEAT]
    # If a B was served, its flag first became visible after the
    # previous TX selection. Include equality for the next flag.
    allowed = phases & ~phase.visible(2,b-1)
    assert allowed and allowed!=phases
    assert again.SETTLED[WAIT]==431 and case[10][WAIT] in ({0:625},{0:618})
    amended = (*case[:10],case[10]|{WAIT:{0:431}},*case[11:])
    bad = again.faults.independent(again.timer.Proof({}).rectangles,amended,
                                  (WAIT,HEAT),split,verify=True)
    def required(mask):
        return 1+max((x for (x,_),bits in bad.items() if mask&bits),default=0)
    no_b = site['earliestA'][order.PROFILE]
    need,full = required(allowed),required(phases)
    assert need<=a<full<=no_b
    assert any(x==need-1 and bits&allowed for (x,_),bits in bad.items())
    return dict(pair=KEY,earliestA=a,earliestB=b,requiredA=need,withoutB=no_b,
                requiredWithoutB=full,phasesWithB=allowed.bit_count(),settled=True)
