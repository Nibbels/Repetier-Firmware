"""X44. First receive gap with a pending old E service and a nonempty ring.

Run as parallel.d.refill_pair [SOURCE 3002.zip 1438.zip]. The optional
archives check the diagnostic prices, never the separate pilot trace.
"""
from functools import lru_cache
import json
import sys
from unittest.mock import patch

FRAME, RX, READ = 640, 82, 33
FRESH = (202, 203, 204, 269, 270)
PULSE, TURN, WAIT = 231, 183, 156
PILOT = 'bdf566d7ee78750bfc57154b1acae820c28072fb'


def certificate(age, ring, picks):
    """picks[j-1] bounds RX j from S while hardware backlog continues."""
    if (not picks or not 0 <= ring <= 255 or
            any(type(x) is not int or x < 0 for x in (age, ring, *picks)) or
            any(a+66 > b for a, b in zip(picks, picks[1:]))):
        raise ValueError('Invalid RX cuts')
    limit = 2 * FRAME - 1
    ages = []
    for j, at in enumerate(picks, 1):
        limit = min(limit, (j+1)*FRAME - at - READ - 1)
        if age > limit or ring+j > 255:
            return None
        ages.append(age + at + READ - (j-1)*FRAME)
        slack = j*FRAME - age - at - RX
        if slack > 0:
            return dict(count=j, ringBy=ring+j, readAges=ages,
                        retiBy=at+RX, lastSlack=slack,
                        ageThroughJ=min(limit, age+slack-1))
    return None


def service(p, direction, rest):
    """Fixed I=36, old saldo/physical DIR, Advance active, no drain."""
    if (p, direction) not in ((-1, -1), (-2, 1)) or type(rest) is not int or not 0 <= rest <= 254:
        raise ValueError('Uncovered E state')
    if rest:
        return WAIT, 101 + 64*(rest+1) + 1
    return (PULSE, 2544) if p == -1 else (TURN, 2744)


def selections(state, grant, b=0, overflow=False, timer_from=0):
    """Consider every insertion of one fresh Timer1 among B, OVF and RX."""
    if type(overflow) is not bool or any(type(x) is not int or x < 0
                                          for x in (grant, b, timer_from)):
        raise ValueError('Invalid durations')
    cost, again = service(*state)
    m = int(b > 0) + int(overflow)
    start = cost + grant + b + 85*overflow
    picks = []
    for i in range(3):
        k = i + m
        # k earlier services. Timer1 may enter after any h of them.
        delay = 2*k
        # If Timer1 cannot enter before the no-Timer1 bound, it cannot
        # delay this selection. Equality still permits preemption.
        if timer_from <= start + i*RX + delay:
            delay = max(delay, max(2*h + FRESH[k-h] for h in range(k+1)))
        at = start + i*RX + delay
        if at >= again:
            break
        picks.append(at)
    return picks


def pilot():
    # Reported cuts of the late N58 branch, in cycles after actual removal.
    zero, s, ends, reads = 145990375, 237, (-15, 625), (667, 750)
    assert ends[1]-ends[0] == FRAME and ends[0] < s < ends[1] < reads[0]
    picks = [r-READ-s for r in reads]
    row = certificate(s-ends[0], 30, picks)
    assert row['count'] == 2 and row['readAges'] == [682, 125]
    return dict(source=PILOT, removal=zero, selected=[s+t for t in picks],
                retiByFromRemoval=s+row['retiBy'], fromA=row)


def examples():
    cases = {}
    for state in ((-1,-1,0), (-2,1,0), (-1,-1,36)):
        for g,b,o,t in ((392,0,False,0), (537,0,False,0), (6,333,False,0),
                        (6,333,True,0), (392,333,False,0), (392,333,False,959)):
            picks = selections(state,g,b,o,t)
            cases[f'{state}/{g}/{b}/{int(o)}/{t}'] = dict(
                picks=picks, proof=certificate(252,30,picks))
    return cases


def linked(source, *archives):
    """Add idle Timer1 openings and two non-pulse A costs to arm_current."""
    import networkx as nx
    from parallel.d import arm_current as arm
    old_motion, old_compa = arm.motion, arm.compa
    checked = {}

    def motion(g, blocked, price, ins, irq):
        result = old_motion(g,blocked,price,ins,irq)
        # Healthy regular entry, no brake/direct/pause, no active line.
        choices = {0xe602:0xe608, 0xe610:0xe61e, 0xe638:0xe63a, 0xe71c:0xe720,
                   0xe724:0xe728, 0xe72e:0xe780, 0xe884:0xe8ae, 0xe8b2:0xe8b6,
                   0xe8b6:0xe8ba, 0xe8c0:0xe8c2, 0xebea:0xec0e}
        h = arm.select(g,choices)
        seen = set()

        @lru_cache(None)
        def until(u,k):
            seen.add(u[0])
            assert u[0] not in (arm.ARM,arm.SAMPLE,0x2d450) and h[u]
            if u not in blocked and u[0] != 0xe7ba:  # omit optional A gate
                if k == 1:
                    return 0
                k -= 1
            return max(price(u,v)+until(v,k) for v in h[u])

        slots = tuple(8+until(next(iter(g)),k) for k in range(1,6))
        assert slots == FRESH and set(choices) <= seen
        assert ins[0xebea][1] == 'breq' and ins[0xec14][1] == 'cli'
        checked['idle'] = slots
        return result

    def compa(g,price,ins):
        result = old_compa(g,price,ins)
        assert result['pulse'] == PULSE and result['spacing'] == [2470,2544,2744]
        # Advance on, nonzero interval. Either 1..254 residual ticks or
        # zero with p=-2 (unsigned p+1 >= 3), DIR forward.
        choices = {0xd8fc:0xd918, 0xd92c:0xd930, 0xd934:0xd938, 0xd93c:0xd940,
                   0xd946:0xd948, 0xd96e:0xd978, 0xda22:0xda26, 0xda2c:0xda2e,
                   0xda34:0xda36, 0xdabe:0xdac0, 0xdac4:0xdace, 0xdad0:0xdaee}
        root = next(iter(g))
        for key, branch, sample, cost in (('wait',0xd962,0xd990,WAIT),
                                          ('turn',0xd960,0xdae8,TURN)):
            h = arm.select(g,choices | {0xd95e:branch})
            h = h.subgraph(nx.descendants(h,root) | {root})
            end, = (u for u in h if not h[u])
            assert end[0] == 0xda16 and ins[end[0]][1] == 'reti'
            assert all(len(h[u]) == 1 for u in h if u != end)
            assert all(u[0] != 0xda44 for u in h)
            assert {u[0] for u in h} & {0xd990,0xda80,0xdae8} == {sample}
            checked[key] = arm.ends(h,root,price,8)[end] + 5
            assert checked[key] == cost
        return result

    with patch.object(arm,'motion',motion), patch.object(arm,'compa',compa):
        report = arm.run(source,*archives)
    assert report['measured']['rx'] == (RX,READ) and report['measured']['ovf'] == 85
    return dict(sha=report['sha'], **checked)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) not in (1,4):
        raise SystemExit(__doc__)
    data = dict(pilotArithmetic=pilot(), conditional=examples())
    if len(sys.argv) == 4:
        data['diagnostic'] = linked(*sys.argv[1:])
    print(json.dumps(data,sort_keys=True))
