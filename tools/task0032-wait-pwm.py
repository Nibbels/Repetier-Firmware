"""COMPB rearm with short Timer1 retries on the reviewed links, before a first miss.

Use the same whole-invocation, queue ownership, clock and advance
assumptions as timer-waits. When a front is released or retired without
activation only Timer1 may activate the next front. No competing owner
switches. Require a clean B grid or previously timely B writes.
"""


def check(board, q, curves, parts, fg, pwm, waits):
    (fragment, prefix, _, full), arms = curves
    phase = q['22']['eventCostDiagnostic']['phaseAndRearmDiagnostic']
    assert (phase['compareSpacingCycles'], phase['visibleFlagToNextEqualityCycles']) == (4096, 4032)
    write = 10 + phase['bodyThroughOcr0bWriteUpperCycles']
    a = 10 + q['21']['ownCpuBodyCycles']
    carry = max(10 + q[str(v)]['ownCpuBodyCycles'] for v in (21, 23, 25, 26, 32))
    # During unbroken B waiting, every open instruction in a T1 selected
    # after visibility needs a return from A or an earlier B. The seventh
    # selection is impossible even with five B (timer-waits lemma).
    assert arms[1][6] == 0
    assert waits['crossing'](7, pwm, a, 10 + prefix[6] + 30) > 0
    chains = list(waits['fresh_chain'](prefix, full, slots=6))
    assert arms[0][12] <= 2
    assert parts['front'][3][:8] == [None]*8
    results = []
    # Back up to the earliest of at most two preceding B flags whose
    # service overlaps the next flag. At depth two admit an older B
    # in flight as an alternative to the initial non-B carry.
    for j, cap in enumerate((1, 3, 4)):
        span = 4031 + 4096*j
        prev = pwm(j) + carry
        if j == 2:
            prev = max(prev, pwm(3))
        # Stop just before A number cap+1 since the first fresh T1
        # entry. There are no restarts here. Each foreground opportunity
        # comes from a foreground service or a T1 that itself used one.
        k = cap + j
        fresh = max(row[k] for _, row in chains if row[k] is not None)
        gap = cap*2304 - (fresh + fg[k] + 10*k + cap*a + pwm(j))
        assert gap > 0

        # Cut at the deadline if necessary. Only the initial T1 can
        # restart A. At most two attempts even on an internal fragment.
        # One initial T1 instruction is in flight or mandatory on return
        # from a carry. Every further open requires a fresh A or prior B.
        free = 1 + span//2304
        attempts = 2
        opens = 1 + free + attempts + j
        assert opens <= 12
        internal = fragment[opens] + 10 + (free+attempts)*a + 5*opens
        # If there is any foreground or a new T1, the initial T1, if
        # present, must return. Use the already bounded fragment to price
        # restart attempts on its actual suffix. Charge an initial open
        # separately at five clocks: it can only be the FIRST instruction.
        rows = []
        for kind, starts in (('active', 0), ('empty', 1)):
            suffix = parts[kind][2]
            events = free + starts + j
            for n, row in chains:
                if kind == 'empty':
                    # No retained queue entry. The next invocation goes
                    # through the idle or CMP gate (>=8 opens), so cannot
                    # finish within the fresh budget or take a tail wait.
                    if n:
                        continue
                    row = [v+10 for v in parts['front'][1]]
                for used in range(min(k, events)+1):
                    if row[used] is None:
                        continue
                    credits = events + 1 + n + 2
                    work = 5 + suffix[events-used] + 10 + row[used]
                    total = work + (free+starts)*a + fg[credits-used] + 5*credits
                    rows.append((total, kind, n, used))
        external, kind, n, used = max(rows)
        upper = max(internal, external) + prev + write - 4096*j
        print('WAIT_PWM', board, j, 'fresh A<=', cap, 'exclusion', gap,
              'external', kind, n, used, 'write', upper,
              'margin', 4032-upper, 'releaseProof=False', flush=True)
        assert upper < 4032
        results.append(upper)
    expected = {'RF1000': [3650, 3315, 1822], 'RF2000-X44': [3706, 3458, 1936],
                'RF2000': [3977, 3962, 2528], 'RF2000v2': [3977, 3962, 2528]}
    if parts['etail_poll'] == 1000:
        assert results == expected[board]
    else:
        assert parts['etail_poll'] == 1280 and full[1] is None
        assert all(now <= old for now, old in zip(results, expected[board]))
        assert results == {'RF1000': [3423, 3315, 1755], 'RF2000-X44': [3476, 3458, 1936],
                           'RF2000': [3768, 3962, 2459], 'RF2000v2': [3768, 3962, 2459]}[board]
    return results
