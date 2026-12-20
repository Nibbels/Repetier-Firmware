"""First RX read on #2943 at Timer1 waits. Not a stream guarantee.

Use the timer-waits premises, an empty RX FIFO before this character,
enabled RX, 640 clocks per character, no owner change or flash stalls.
After any return to foreground assume a new opportunity in <=5 clocks.
Competitor budgets include a nested carry. The cut is the first UDR read
or its deadline, whichever comes first.
"""
import json
import os


def check(z, board, q, parts):
    wire = json.loads(z.read('task0032/linked-transport.json'))
    tail = json.loads(z.read('task0032/compare-tail.json'))
    assert wire['candidate_sha'] == tail['candidate_sha'] == os.environ['TARGET_SHA']
    rx = wire['boards'][board]
    assert rx['elf_sha256'] == q['17']['conditionalOwnCpuBudget']['elfSha256']
    assert wire['character_cycles'] == 640 and wire['uart_baud'] == 250000
    assert rx['rx'] and all(p['reads'] == 1 and p['first_read'] == [33] for p in rx['rx'])
    read, deadline = 33, 2*wire['character_cycles']
    timer = tail['boards'][board]
    assert len(timer['paths']) == 2 and max(p['cycles'] for p in timer['paths']) <= 115
    assert 128 - timer['max_cycles'] > 5
    hal = z.read(board + '/build/sketch/HAL.cpp').decode()
    for marker in ('const uint16_t earliest = TCNT1 + 128U + serviceTicks;',
                   'if (top < earliest) top = earliest;', 'stepperWait = delay + 1U;',
                   'stepperWait = CompareDeadline::remaining(delay, actual, TIFR1 & _BV(OCF1A));'):
        assert marker in hal
    assert 'return nominalTop + 1UL;' in z.read(
        board + '/build/sketch/CompareDeadline.h').decode()
    event = q['22']['eventCostDiagnostic']
    base = 10 + event['baseBodyCycles']
    key = base + event['eventSurchargeCycles']['keyScan']
    a = 10 + q['21']['ownCpuBodyCycles']
    ovf = 10 + q['23']['ownCpuBodyCycles']
    assert ovf < a < base
    front = parts['front']
    assert front[3][:8] == [None]*8

    # Require TCNT1 <= 65375 at a fast sample, <= 65407 at a slow
    # sample, a live CTC counter, no UINT32_MAX delay, a sticky old
    # compare visible at the flag test and no motion-wait invalidation.
    # RX completes inside the indicated T1 (including during a nested
    # service). An in-flight instruction can spend one initial opening.
    # Within T1 every additional open needs one non-T1 return. Each T1
    # returning to foreground also costs a resumed instruction there.
    def during(kind, count):
        fragment, _, suffix, _ = parts[kind]
        # Cut inside the first T1, or leave through its RETI.
        bound = 10 + fragment[count]
        for inside in range(count+1):
            # If no other vector intervenes in foreground, another T1
            # within five clocks requires a sticky compare: the normal
            # min TOP is sampled TCNT1+128 or later. A sticky compare
            # leaves positive stepperWait for the next CMP invocation.
            # With one foreground service all credit is gone, so any
            # next owner stops at the common first admission gate.
            # Release and warmup leave no active slot independently.
            remaining = count-inside
            if count > 1:
                assert kind in ('release', 'warmup')
            assert remaining <= 2 and front[1][0] == 202
            bound = max(bound, 10 + suffix[inside] + 10 + front[1][remaining])
        return bound + 5 + 5*(count+1) + 5*(count+1) + read

    # The first gate is common even when an intervening foreground
    # interrupt has allowed an ordinary comparison to become due.
    assert max(parts[k][1][0] for k in ('regular', 'wait')) <= front[1][0]

    # Separate these from the more permissive follow-up cases. All
    # competitors nest in this T1. The old flag is clear at the test
    # after TOP commit, so the first foreground opportunity wins.
    def clean(kind, *competitors):
        count = len(competitors)
        return (10 + parts[kind][0][count] + 5 + 5*count
                + 5 + sum(competitors) + read)

    cases = {}
    for kind in ('release', 'warmup', 'etail', 'retry', 'fast_retry'):
        cases[kind] = [during(kind, 0), during(kind, 1)]

    # The byte becomes visible between T1 selection and the first
    # admission inclusive. A front/CMP invocation cannot return after
    # two nested services. An ordinary step cannot return after one.
    assert parts['regular'][3][:2] == [None]*2
    gate = dict(front=10 + front[1][2] + 10 + key + a + read,
                step=10 + parts['regular'][1][1] + 5 + key + read)
    # Event costs above are per-vector maxima. Two competitors mean
    # one of each named kind, not two copies of the more expensive one.
    rows = dict(release_base=cases['release'][1]+base,
                release_pair=during('release', 2)+a+ovf,
                warmup_A=cases['warmup'][1]+a,
                tail_base=cases['etail'][1]+base,
                fast_retry_base=cases['fast_retry'][1]+base,
                all_retry_alone=cases['retry'][0],
                clean_retry_A=clean('retry', a),
                clean_warmup_pair=clean('warmup', a, ovf),
                clean_tail_key=clean('etail', key))
    uncovered = dict(warmup_pair=during('warmup', 2)+a+ovf,
                     all_retry_A=cases['retry'][1]+a,
                     tail_key=cases['etail'][1]+key)
    # These are failed sufficient criteria, not observed overruns.
    assert min(uncovered.values()) >= deadline
    limit = max(*rows.values(), *gate.values())
    assert limit < deadline
    assert limit == {'RF1000': 1240, 'RF2000-X44': 1240,
                     'RF2000': 1256, 'RF2000v2': 1256}[board]
    print('WAIT_RX', board, 'phase', rows, 'first gate', gate, 'open', uncovered,
          'releaseProof=False', flush=True)
    return rows, gate
