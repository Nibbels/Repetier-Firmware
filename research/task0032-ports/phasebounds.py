"""Consecutive UDR reads under ADC, foreground mask and movement overlap."""

from rx_chain import BYTE, GAP, READ, consecutive


def until_idle(work, rx, *, occupied=False):
    """Keep RX pending across the preceding return (ties included)."""
    result = consecutive(work, rx, occupied=occupied)
    return [read for read, _ in result] if result else None


def foreground_windows(fg, profiles, events, own, pre):
    """Charge the same foreground curve once across all intervening services.

    No older byte. All listed competitors at most once through the whole
    chain. A new T1 in the selected class cannot return within its prefix.
    If no T1 is selected, all returns can instead go to the foreground.
    """
    a, ovf, rx, tx = (own[v] for v in (21, 23, 25, 26))
    out = {}

    def case(name, g, n, cost, *t1):
        times = []
        for i in range(7 - n):
            k = i + n

            # Initial in-flight instruction, plus one opportunity per
            # nested return. A foreground arrival in a lower vector
            # already has its return charged among these opportunities.
            def cpu(j):
                return min(GAP + g[j], g[j + 1])

            work = cpu(k)
            if t1:
                if k >= len(t1):
                    break
                work = max(work, max(cpu(j) + t1[k - j] for j in range(k + 1)))
            times.append(work + cost)
        result = until_idle(times, rx)
        out[name] = result
        return result

    # A73 unfiltered nonterminal masks. Neither thermal nor stop branches
    # are removed in this first case.
    case("all", fg, 0, 0)
    # Event mask 4 is publication only, 6 adds compensation. Retain all
    # phase combinations when a row says 'any'. Select no TOV3 handling
    # or at most one, never transfer that premise to a different row.
    plain, once, _ = events
    reg, one, short, alt = (profiles[k] for k in ("regular", "one", "short", "short_one"))
    adc = max(plain[m] for m in (4, 6))
    live = max(once[m] for m in (4, 6))
    case("fg_adc", reg, 1, adc)
    case("fg_wrap", one, 1, plain[0])
    case("fg_eo", one, 2, a + ovf)
    case("quiet_adc", short, 1, live)
    case("quiet_wrap", alt, 1, adc)
    case("quiet_adc_ot", short, 3, adc + ovf + tx)
    case("quiet_any", short, 1, max(plain.values()))
    case("quiet_x", short, 1, plain[0], *pre)
    case("quiet_xeo", short, 2, a + ovf, *pre)
    return out


def xef_windows(pre, resume, tail, events, own):
    """Fresh active X/E step. One old and one new Timer1 at most.

    The first byte waits through the previous suffix, one intervening
    service and a fresh T1 with one nested competitor. PWM and overflow
    can trade places. Allow COMPA as well after the first RX has begun.
    """
    plain, once, wide = events
    _, settled, whole = tail
    a, ovf, rx = (own[v] for v in (21, 23, 25))
    result = {}

    def series(prior, fg, b, opened=1):
        # The RX ISR is not nested. Its service never purchases two openings.
        return until_idle(
            [
                prior + fg + b + ovf + pre[opened + i + int(i > 0)] + (a if i else 0)
                for i in range(3)
            ],
            rx,
        )

    for name, b in (
        ("adc", plain[4]),
        ("adc_cmp", plain[6]),
        ("adc_wrap", once[4]),
        ("adc_any", max(wide.values())),
    ):
        budget = 2 * BYTE - 1 - b - ovf - pre[1] - READ
        result[name] = budget
        if budget >= 0:
            assert series(0, budget, b) and not series(0, budget + 1, b)
    # Also allow BOTH services in the new T1. Never spend the same
    # foreground clocks again after a return. No prior suffix assumed.
    free = 2 * BYTE - 1 - plain[4] - ovf - pre[2] - READ
    assert series(0, free, plain[4], 2) and not series(0, free + 1, plain[4], 2)
    result["either"] = free

    # At the second completion one byte is still unread and ADC is
    # already running. A foreground B leaves one foreground return
    # and a fresh T1 with nested overflow. A nested B resumes T1 at
    # its first gate. The first read must be strictly before 640.
    def occupied(clocks, nested):
        gate = resume if nested else pre
        return until_idle(
            [
                clocks + gate[1 + i + int(i > 0)] + (0 if nested else GAP + ovf) + (a if i else 0)
                for i in range(4)
            ],
            rx,
            occupied=True,
        )

    result["settled"] = series(settled, 2 * GAP, plain[4])
    for nested in (False, True):
        name = "nested" if nested else "foreground"
        bound = BYTE - 1 - READ - (resume[1] if nested else GAP + ovf + pre[1])
        result[name] = bound
        assert occupied(bound, nested) and not occupied(bound + 1, nested)
        # Reconstruct the maximum age of the first completion at B
        # selection. If execution of B still straddles the next byte,
        # only this residual may remain. With B nested, overflow was
        # first. Otherwise charge overflow in the new Timer1 instead.
        start = settled + GAP + (GAP + ovf + pre[0] if nested else 0)
        carry = start + plain[4] - BYTE
        assert start < BYTE and 0 < carry <= bound
        assert occupied(carry, nested) == [v - BYTE for v in result["settled"]]
        result[name + "_carry"] = carry
    result["wide"] = series(whole, 2 * GAP, plain[4])
    return result


def idle_windows(quiet, events, own, grant):
    """ADC then overflow in the inactive Timer1. One late A at most.

    The first two nested selections precede stepSlowedZCompensation.
    Even when its full cost is allowed, its work comes after RX1
    selection. Verify RX2 separately, including a possible late COMPA.
    """
    a, ovf, rx = (own[v] for v in (21, 23, 25))
    b = events[0][4]

    def series(gates, late, clocks, occupied=False, overflow=ovf):
        gate = gates[int(occupied)]
        work = []
        for i in range(4):
            t = gate[2 + i + int(i >= late)]
            work.append(clocks + overflow + t + (0 if occupied else b) + (a if i >= late else 0))
        return until_idle(work, rx, occupied=occupied)

    def limits(gates, late):
        # The second read can bind before the first in the unfiltered
        # correction body. Check all reads rather than using RX1 alone.
        def budget(occupied):
            lo, hi = -1, 2 * BYTE
            while hi - lo > 1:
                mid = (lo + hi) // 2
                if series(gates, late, mid, occupied):
                    lo = mid
                else:
                    hi = mid
            assert not series(gates, late, hi, occupied)
            return lo

        allowed, residual = budget(False), budget(True)
        assert residual >= 0
        if allowed < 0:
            # Even zero foreground does not suffice in this relaxation.
            return None, residual
        start = allowed + gates[0][0]
        assert start < BYTE and start + b - BYTE == residual
        assert series(gates, late, residual, True) == [
            v - BYTE for v in series(gates, late, allowed)
        ]
        return allowed, residual

    saturated, any_age, correction = quiet
    pre, resume = saturated
    allowed, residual = limits(saturated, 1)
    ordinary, same = limits(any_age, 1)
    assert residual == same == 454 and ordinary == allowed - 27
    early, first = limits(correction, 1)
    later, second = limits(correction, 2)
    assert 0 < later < ordinary and first < second < residual
    assert (early is None) == (own[21] == 283)
    carry = 365 + pre[0] + b - BYTE
    assert 0 < ordinary < 365 <= allowed and 0 < carry <= residual
    masked365 = series(saturated, 1, 365)
    assert masked365 and series(any_age, 1, 365) is None
    assert series(saturated, 1, carry, True) == [v - BYTE for v in masked365]
    # Arrival immediately after the positive-duty CLI. Allow a full
    # instruction after SREG restore, including when the emulator
    # takes a pending interrupt immediately after OUT.
    assert grant["overflow"] == 82 and ovf == 87
    heater = {}
    for kind in ("alone", "zero", "any"):
        g = grant[kind]
        pending = g + pre[0] + b - BYTE
        assert g + pre[0] < BYTE and pending > 0
        for label, charge in (("normal", ovf), ("fraction", grant["overflow"])):
            result = series(saturated, 1, g, overflow=charge)
            assert bool(result) == (g <= allowed + ovf - charge)
            second_byte = series(saturated, 1, pending, True, charge)
            assert second_byte == ([v - BYTE for v in result] if result else None)
            heater[kind + "_" + label] = result
    assert bool(heater["any_fraction"]) == (a == 265)
    assert bool(heater["alone_normal"]) == (a != 283)
    return dict(
        grant=grant,
        heater=heater,
        pre=pre,
        resumed=resume,
        foreground=allowed,
        residual=residual,
        masked365=masked365,
        carry365=carry,
        correction_pre=correction[0],
        limits=dict(settled=allowed, any_age=ordinary, correction=later, correction_early=early),
        correction_residual=(second, first),
    )


def key_windows(own, prices, ticks, keys, grant, pre, resume, tail, quiet, *, worst=False):
    """Charge the heated fixture's ADC *and* key scan, including late A.

    Before the moving entry charge a settled T1 tail, two foreground
    opportunities and one of B or O. Before the inactive entry charge
    a positive channel-zero heater grant, then B and O inside Timer1.
    Keep the joint cut at byte two even if the linked row fails.
    """
    assert set(keys) == set(ticks) == {"none", "temperature", "scan", "both"}
    assert max(ticks.values()) == prices[4]
    assert all(0 < keys[k] < prices[12] for k in keys)
    selected = keys["both" if worst else "none"]
    a, ovf, rx = (own[v] for v in (21, 23, 25))
    result = {}

    def check_path(name, before, gate, openings, overflow, cuts):
        def charges(prior, curve):
            # One possible COMPA after the first selection. It consumes
            # one opening in addition to those used by completed RX ISRs.
            return [
                prior + curve[openings + i + int(i > 0)] + (a if i else 0)
                for i in range(4)
            ]

        work = charges(before + overflow, gate)
        limit = 2 * BYTE - 1 - READ - work[0]

        def series(pwm):
            first = until_idle([v + pwm for v in work], rx)
            for start, remaining, curve in cuts:
                # The second completion is inside B. Rebuild the remaining
                # work from the actual return context and the unspent O.
                assert 0 < start < BYTE < start + pwm
                rest = start + pwm - BYTE
                second = until_idle(charges(rest + remaining, curve), rx, occupied=True)
                assert second == ([t - BYTE for t in first] if first else None)
            return first

        assert series(limit) and series(limit + 1) is None
        assert series(prices[12]) is None
        reads = series(selected)
        assert all(bool(series(v)) == (v <= limit) for v in keys.values())
        result[name] = dict(
            pwmLimit=limit, reads=reads, carry=[t + selected - BYTE for t, _, _ in cuts]
        )

    for mode, o in (("normal", ovf), ("fraction", grant["overflow"])):
        suffix = tail[1] + 2 * GAP
        # B in foreground leaves one gap and O to pay before RX.
        # B in Timer1 has already paid both gaps, O and the entry.
        move = [(tail[1] + GAP, GAP + o, pre), (suffix + o + pre[0], 0, resume)]
        check_path("move_" + mode, suffix, pre, 1, o, move)
        for i, label in enumerate(("idle", "any_age")):
            entry, resumed = quiet[i]
            idle = [(grant["alone"] + entry[0], o, resumed)]
            check_path(label + "_" + mode, grant["alone"], entry, 2, o, idle)
    return result


def check(board, fg, profiles, events, own, pre, resume, tail, quiet):
    grant = profiles.pop("heater")
    ticks, keys = profiles.pop("ticks"), profiles.pop("keys")
    coupled = key_windows(own, events[0], ticks, keys, grant, pre, resume, tail, quiet)
    print(
        "RX_KEYS",
        board,
        dict(plain=ticks, released=keys, paths=coupled),
        "releaseProof=False",
        flush=True,
    )
    # If none of the latched heater values equals the old counter,
    # charge *both* tick stores. No alignment of their periods assumed.
    plateau = profiles.pop("plateau")
    assert all(0 < plateau[k] < keys[k] and ticks[k] < keys[k] for k in keys)
    heavy = key_windows(own, events[0], ticks, plateau, grant, pre, resume, tail, quiet, worst=True)
    if board == "RF2000-X44":
        assert plateau["both"] == heavy["idle_normal"]["pwmLimit"] == 582
        assert heavy["idle_normal"]["reads"][0] == 2 * BYTE - 1
        assert heavy["idle_normal"]["carry"] == [454]
        assert heavy["move_normal"]["reads"][0] == 1276
    print(
        "RX_PLATEAU", board, dict(cost=plateau, paths=heavy), "releaseProof=False", flush=True
    )
    assert own[25] == 86 and len(events) == 3
    assert all(
        len(v) == 11 and v == sorted(v) and all(t <= fg[i] for i, t in enumerate(v))
        for v in profiles.values()
    )
    assert all(events[0][i] <= events[1][i] <= events[2][i] for i in events[0])
    idle = idle_windows(quiet, events, own, grant)
    print("RX_IDLE", board, idle, "releaseProof=False", flush=True)
    rows = foreground_windows(fg, profiles, events, own, pre)
    assert len(rows) == 10 and all(rows.values())
    restricted = xef_windows(pre, resume, tail, events, own)
    assert restricted["settled"] and restricted["wide"] is None
    assert restricted["nested"] == 431 and restricted["foreground"] == 166
    assert restricted["adc_wrap"] < restricted["adc_cmp"] < restricted["adc"]
    assert restricted["adc_any"] < 0
    assert restricted["adc_cmp"] < tail[1] + 2 * GAP <= restricted["adc"]
    # Equality at a UDR deadline fails. Equality at RETI extends the
    # chain, even if all its individual reads so far would pass.
    rx = own[25]
    assert until_idle([2 * BYTE - READ], rx) is None
    assert until_idle([BYTE - READ], rx, occupied=True) is None
    assert until_idle([BYTE - rx], rx) is None
    assert until_idle([BYTE - rx, BYTE - rx], rx) == [BYTE - rx + READ, BYTE + READ]
    print(
        "RX_MASK",
        board,
        {k: v[:5] for k, v in profiles.items()},
        rows,
        "releaseProof=False",
        flush=True,
    )
    print(
        "RX_ADC",
        board,
        "gate",
        pre,
        "resume",
        resume,
        "tail",
        tail,
        restricted,
        "releaseProof=False",
        flush=True,
    )
    return idle["limits"]
