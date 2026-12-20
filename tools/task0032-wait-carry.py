"""First UDR during a positive E poll on the open link.

Run only after the linked poll and event graph checks. Keep the healthy
queue/IRQ ownership, empty RX FIFO, 640-clock byte, one nonnesting B and
no other competitor of wait-rx. No Timer1 spacing assumption. Distinguish
a B in flight when RX becomes visible from a B that can still be selected.
"""
from functools import lru_cache
import json


def helper(g, ins, cost, target, wait, blocked):
    """Time to RX arbitration at a CALL or inside the saved-SREG helper."""
    call = wait - 8
    ret = call + 4
    assert ins[call][1] == 'call' and 'pendingNominalExtrusion()' in ins[call][2]
    base = target(ins[call][2])
    active = {x for x in g if ret in x[1]}
    starts = {x for x in g if x[0] == call}
    assert starts and active and all(x in blocked for x in starts)
    assert {y[0] for x in starts for y in g.successors(x)} == {base}

    # A positive poll must still execute the four open LDIs loading
    # 1280. An arrival before this sequence thus cannot reach T1 RETI
    # through one in-flight instruction plus at most one B return.
    for i in range(4):
        rows = [x for x in g if x[0]==wait+2*i]
        assert ins[wait+2*i][1]=='ldi' and rows and not blocked.intersection(rows)
        if i < 3:
            assert all({y[0] for y in g.successors(x)}=={wait+2*i+2} for x in rows)

    # Charge the first (possibly mandatory resumed) instruction in full.
    # A still unselected B can buy one more open instruction. No sink
    # may precede the next admission in either calculation.
    @lru_cache(None)
    def clocks(x, credit):
        after = list(g.successors(x))
        assert after and credit >= 0
        return cost(ins[x[0]][1]) + max(
            0 if y not in blocked and not credit else clocks(y, credit - int(y not in blocked))
            for y in after)

    # Overapproximate possible return sites, even the delayed SREG pop.
    resume = {(x[0]-base, x in blocked, clocks(x, 0)) for x in active if x[-1]}
    assert resume == {(0,False,2), (2,False,1), (4,False,33), (12,True,2), (14,False,5)}
    nested = max(t for _, _, t in resume)
    selectable = max(clocks(x, 1) for x in active | starts)
    assert (nested, selectable) == (33, 38)
    return nested, selectable


def resume(g, ins, cost, target, wait, blocked):
    pair = helper(g, ins, cost, target, wait, blocked)
    # Disturb the pre-CLI, post-SREG and RET states one at a time.
    base = target(ins[wait-8][2])
    for off in (0, 2, 4, 12, 14):
        flip = {x for x in g if x[0]==base+off and wait-4 in x[1]}
        assert flip
        try:
            helper(g, ins, cost, target, wait, blocked ^ flip)
        except AssertionError:
            continue
        raise AssertionError(('accepted helper mutation', off))
    return pair


def check(z, board, q, parts, tables, limits, open_tail, resume):
    wire = json.loads(z.read('task0032/linked-transport.json'))
    byte = wire['character_cycles']
    read, = {r['first_read'][0] for r in wire['boards'][board]['rx']}
    assert (parts['etail_poll'], read, byte) == (1280, 33, 640)
    assert not q['22']['interruptOpenSites'] and not q['22']['unresolvedOwnCpuCycles']
    deadline = 2*byte
    _, recent, aligned = limits(z, board, q, tables)
    # masks: heater frame 1, compensation 2, ADC publication 4, key 8.
    # limits() proves no heater/key collision and checks the recency
    # and phase implications separately. No live-lease shortening.
    two = max(tables[2].values())
    no_adc = max(v for mask,v in tables[2].items() if not mask & 4)
    aligned_zero = max(v for mask,v in tables[0].items() if not (mask & 4 and mask & 9))
    assert recent == tables[1][14] and aligned == tables[1][6]
    assert no_adc == tables[2][10] and aligned_zero == tables[0][6]

    # B interrupted the active tail before RX became visible. Its return
    # spends the mandatory instruction. Timer1 entry was already paid.
    # Either the next opening wins, or the suffix reaches RETI followed
    # by <=5 foreground clocks and at most one arbitrary fresh T1 prefix.
    frag, _, suffix, _ = parts['etail']
    for k in ('regular', 'wait'):
        assert parts[k][3][0] is None
    next_t1 = 10 + max(parts[k][1][0] for k in ('regular', 'wait'))
    nested = 5 + max(frag[0], suffix[0] + 5 + next_t1) + read
    foreground = 5 + next_t1 + read
    pending = open_tail(parts, 1, read)
    assert (nested, foreground, pending) == (364, 250, 601)
    costs = dict(helper_running=resume[0]+two+read, helper_selectable=resume[1]+two+read,
                 before_running=5+frag[0]+read+recent,
                 before_selectable=10+5+frag[1]+5+read+aligned,
                 nested_aligned=nested+aligned, foreground_recent=foreground+recent,
                 selectable_no_adc=pending+no_adc, selectable_aligned_zero=pending+aligned_zero)
    assert max(costs.values()) < deadline
    # Minimum elapsed B time when requiring neither aligned publications
    # nor a recent publication. A selection tie gives no such head start.
    ages = []
    for pwm in (recent, two):
        elapsed = nested+pwm-(deadline-1)
        assert 0 < elapsed < pwm
        assert nested+pwm-elapsed < deadline <= nested+pwm-(elapsed-1)
        ages.append(elapsed)

    # A counterexample to synchronized counters from recency alone.
    # Two missed conversions since service 2528 put publication on 2562,
    # also a key scan and compensation. Only a phase witness, not a
    # hardware overrun or an assertion about the exact Timer3 phase.
    hal = z.read(board + '/build/sketch/HAL.cpp').decode()
    for marker in ('static uint8_t compensationCountdown=62;',
                   'static bool longCompensationPeriod=false;', 'if(--compensationCountdown==0)',
                   'longCompensationPeriod=!longCompensationPeriod;',
                   'compensationCountdown=longCompensationPeriod?63:62;',
                   'pwm_count_heater += heaterPwmStep;'):
        assert marker in hal
    n = 62 + 20*125
    start = n-34
    assert start % 32 == 0 and n%4 == 2 and (2*n)&4 and (2*(n-1))%256
    assert sum(i not in (start+3,start+5) for i in range(start+1,n+1)) == 32
    assert tables[1][14]+nested >= deadline
    assert pending+aligned >= deadline
    assert costs['helper_running'] >= byte  # one older unread RX invalidates the test
    if board in ('RF2000','RF2000v2'):
        assert costs['helper_selectable'] + 10 + q['23']['ownCpuBodyCycles'] >= deadline
    print('POLL_CARRY', board, 'helper', resume, 'controls rejected', 5, 'PWM', (two,recent,aligned,no_adc,aligned_zero),
          'first UDR', costs, 'nested elapsed', ages, 'controls', (nested+recent,pending+aligned),
          'releaseProof=False', flush=True)
