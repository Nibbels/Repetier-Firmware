"""First RX read at Timer1 waits. Not a stream guarantee.

Use the timer-waits premises, an empty RX FIFO before this character,
enabled RX, 640 clocks per character, no owner change or flash stalls.
After any return to foreground assume a new opportunity in <=5 clocks.
Competitor budgets include a nested carry. The cut is the first UDR read
or its deadline, whichever comes first.
"""
import json
import os


def open_tail(parts, count, read):
    # At most one competing service, possibly a carry. Start anywhere
    # inside an exhausted-queue invocation, including its entry. Allow
    # the very next T1 immediately after RETI and the mandatory foreground
    # instruction, regardless of TOP, stickiness or which path it takes.
    assert parts['etail_poll'] == 1280 and count in (0,1)
    fragment, _, suffix, _ = parts['etail']
    values = [10 + fragment[count]]
    for kind in ('regular', 'wait'):
        _, prefix, _, full = parts[kind]
        assert full[0] is full[1] is None
        for inside in range(count+1):
            for between in range(count-inside+1):
                used = count-inside-between
                values.append(10 + suffix[inside] + 5*(1+between) + 10 + prefix[used])
    # Include the initial in-flight or resumed instruction separately,
    # and a conservative extra 5 clocks per nested return.
    return max(values) + 5 + 5*count + read


def check(z, board, q, parts, pwm_key, tables, fifo):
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

    def retired_warmup(count):
        # Both outcomes of CompareDeadline::remaining are positive:
        # 100001 when sticky, otherwise 100000 - actual (uint16).
        # Even with intervening services the next T1 is a continuation
        # and cannot finish. No foreground code discards the remainder.
        deadline_source = z.read(board + '/build/sketch/CompareDeadline.h').decode()
        assert 'nominalTop > programmedTop ? nominalTop - programmedTop : 0' in deadline_source
        assert 'static constexpr long warmupDelayTicks = 100000L;' in z.read(
            board + '/build/sketch/MoveQueue.h').decode()
        fragment, _, suffix, full = parts['warmup']
        assert full[count+1] is None
        prefix = parts['continuation'][1]
        # Independently allow a free initial open, or charge that first
        # opcode at five clocks. Both bounds cover the same initial cut.
        def first(curve, k):
            return min(curve[k+1], 5 + curve[k])
        worst = 10 + first(fragment, count)
        # Reaching RETI from hardware entry would require a complete
        # invocation with <=count+1 opens, excluded above. Returning
        # suffixes therefore started after entry was already paid.
        for inside in range(count+1):
            for between in range(count-inside+1):
                # One mandatory foreground instruction on T1 return,
                # one more after each competitor selected in foreground.
                remaining = count-inside-between
                work = first(suffix, inside) + 5*(1+between) + 10 + prefix[remaining]
                worst = max(worst, work)
        return worst + 5*(count+1) + read

    opened = parts['etail_poll'] == 1280
    def tail_with_keys():
        if opened:
            assert 0 < pwm_key <= key
            return open_tail(parts, 1, read) + pwm_key
        # One B, possibly in progress. Use the complete first T1 body
        # even for a cut before RETI. This includes the in-flight opcode.
        # With B nested there, only one foreground instruction intervenes
        # and a second T1 cannot get through its first gate.
        body = parts['etail_body']
        nested = 10 + body + 5 + 10 + front[1][0]
        # Otherwise a returning suffix has no nested service after RX.
        # Charge the in-flight opcode separately for this suffix. B in
        # foreground can cost another resumed instruction, allowing any
        # second T1. B in the next T1 requires an immediate continuation
        # (sticky flag), which cannot retire with one nested service.
        suffix = 10 + 5 + parts['etail'][2][0]
        between = suffix + 2*5 + 10 + front[1][0]
        following = suffix + 5 + 10 + front[1][1]
        assert parts['continuation'][3][:2] == [None]*2
        assert 0 < pwm_key <= key
        # Keep the same two five-clock admission allowances as during().
        return max(nested, between, following) + pwm_key + 2*5 + read

    cases = {}
    for kind in ('release', 'warmup', 'etail', 'retry', 'fast_retry'):
        if opened and kind == 'etail':
            cases[kind] = [open_tail(parts, 0, read), open_tail(parts, 1, read)]
        else:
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
                warmup_pair=retired_warmup(2)+a+ovf,
                warmup_base=retired_warmup(1)+base,
                warmup_A=cases['warmup'][1]+a,
                tail_base=cases['etail'][1]+base,
                tail_key=tail_with_keys(),
                fast_retry_base=cases['fast_retry'][1]+base,
                all_retry_alone=cases['retry'][0],
                admission_retry_A=during('admission_retry', 1)+a,
                clean_retry_A=clean('retry', a),
                clean_warmup_pair=clean('warmup', a, ovf),
                clean_tail_key=clean('etail', key))
    # Replacing the CMP requirement with the idle/CMP union loses
    # the proof. Keep that looser calculation as a negative control.
    assert during('warmup', 2)+a+ovf >= deadline
    control = dict(unfiltered_retry_A=cases['retry'][1]+a,
                   unfiltered_tail_key=cases['etail'][1]+key)
    # A failed sufficient criterion is not an observed overrun. The
    # broader key cost itself fits the deadline on the open link.
    assert rows['admission_retry_A'] == {
        'RF1000': 1214, 'RF2000-X44': 1211, 'RF2000': 1232, 'RF2000v2': 1232}[board]
    limit = max(*rows.values(), *gate.values())
    assert limit < deadline
    if opened:
        assert control['unfiltered_retry_A'] >= deadline > control['unfiltered_tail_key']
        assert rows['tail_key'] == {
            'RF1000': 1110, 'RF2000-X44': 1132, 'RF2000': 1124, 'RF2000v2': 1124}[board]
        assert limit == {'RF1000': 1251, 'RF2000-X44': 1271,
                         'RF2000': 1269, 'RF2000v2': 1269}[board]
    else:
        assert rows['tail_key'] == {
            'RF1000': 1252, 'RF2000-X44': 1274, 'RF2000': 1266, 'RF2000v2': 1266}[board]
        assert min(control.values()) >= deadline
        assert limit == {'RF1000': 1252, 'RF2000-X44': 1274,
                         'RF2000': 1267, 'RF2000v2': 1267}[board]
    print('WAIT_RX', board, 'phase', rows, 'first gate', gate, 'loose controls', control,
          'releaseProof=False', flush=True)
    # Keep the original bounds and controls. Replace just the B cost
    # for additional paired cases, allowing optional heater or CMP.
    frame = max(tables[2][m] for m in (0, 1))
    comp = max(tables[2][m] for m in (0, 2))
    extra = dict(release_frame=cases['release'][1]+frame,
                 fast_retry_frame=cases['fast_retry'][1]+frame,
                 tail_frame=rows['tail_key']-pwm_key+frame,
                 release_comp=cases['release'][1]+comp,
                 fast_retry_comp=cases['fast_retry'][1]+comp,
                 tail_comp=rows['tail_key']-pwm_key+comp)
    assert max(extra.values()) < deadline
    print('WAIT_EVENTS', board, extra, 'releaseProof=False', flush=True)
    fifo(z, board, q, parts, tables, read, wire['character_cycles'])
    return rows, gate
