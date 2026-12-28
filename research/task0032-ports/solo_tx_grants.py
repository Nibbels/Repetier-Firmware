"""X44 #2995 setHeaterDuty. Use solo_tx_heater.rows(..., warm=proof, split=True).
See solo_tx_grants.md for the extra condition on the exclusive rows.
"""


def evaluate(ins, sites, cost, target, solve, snapshots, duties):
    def op(pc):
        return ins[pc][1], ins[pc][2].split(";")[0].strip().lower()

    def branch(pc, name, dst):
        assert ins[pc][1] == name and target(ins[pc][2]) == dst

    # requestedDuty[1] and the same byte selected by channel at 0xe4d2.
    for pc, reg in ((0xdbf4, "r25"), (0xd180, "r24")):
        assert op(pc) == ("lds", reg + ", 0x07ed")
        assert op(pc+4) == ("and", reg + ", " + reg)
    branch(0xdbfa, "breq", 0xdc1c)
    branch(0xd186, "brne", 0xd18a)
    branch(0xd188, "rjmp", 0xd22e)
    assert [op(p) for p in range(0xe4c6, 0xe4d4, 2)] == [
        ("mov", "r24, r17"), ("ldi", "r25, 0x00"), ("movw", "r30, r24"),
        ("subi", "r30, 0x14"), ("sbci", "r31, 0xf8"), ("movw", "r12, r30"), ("ld", "r9, z")]
    assert op(0xe4dc) == op(0xe528) == ("cpse", "r9, r1")
    branch(0xe4de, "rjmp", 0xe514)
    branch(0xe52a, "rjmp", 0xe52e)
    assert op(0xe52c) == ("out", "0x18, r16")
    assert op(0xe4e8) == ("and", "r17, r17")
    branch(0xe4ea, "breq", 0xe520)
    assert op(0xe4ec) == ("cpi", "r17, 0x01")
    branch(0xe4ee, "brne", 0xe4f2)
    branch(0xe4f0, "rjmp", 0xe578)
    # Loss of continuity leaves only SampleBusy. During a continuous
    # wrap a surviving SampleReserved implies ReservationPrevious.
    assert op(0xe48c) == ("sbrs", "r24, 3")
    branch(0xe48e, "rjmp", 0xe454)
    assert op(0xe49c) == ("sbrs", "r20, 6")
    free = []
    for c in range(3):
        data = "0x%04x" % (0x88c+c)
        busy, check, reserved = 0xd22e+10*c, 0xd1b6+20*c, 0xd206+16*c
        assert op(busy) == op(check-10) == ("lds", "r24, "+data)
        assert op(busy+4) == ("andi", "r24, 0x04")
        assert op(busy+6) == op(check+6) == ("sts", data+", r24")
        assert op(check) == ("sbrs", "r24, 6")
        branch(check+2, "rjmp", reserved)
        assert op(check+4) == ("andi", "r24, 0xa7")
        assert op(reserved) == ("sbrs", "r24, 3")
        branch(reserved+2, "rjmp", check+6)
        assert op(reserved+4) == ("ori", "r24, 0x40")
        branch(reserved+6, "rjmp", check+6)
        free.append({check: check+2, reserved: reserved+2})
    result = {}
    for channel in (0, 1):
        gates = {0xd254: 0xd256 if channel else 0xd266, 0xd258: 0xd25a,
                 0xe4ea: 0xe4ec if channel else 0xe520, 0xe4ee: 0xe4f0,
                 0xd1ec: 0xd1f0, 0x9fea: 0x9fec}
        exclusive = free[1-channel] | free[2]
        for hot in (0, 1):
            for bed in (0, 1):
                active = (hot, bed)[channel]
                old = duties[hot] | {0xdbfa: 0xdbfc if bed else 0xdc1c,
                                     0xd186: 0xd18a if bed else 0xd188,
                                     0xe4dc: 0xe4de if active else 0xe4e0,
                                     0xe528: 0xe52a if active else 0xe52c}
                sync = {0xe49c: 0xe4a0} if hot or bed else {0xe48c: 0xe48e}
                for sole in (False, True):
                    base = gates | old | (exclusive if sole else {})
                    group = tuple(solve(base | snap | (sync if i else {}))
                                  for i, snap in enumerate(snapshots))
                    for row in group:
                        first = row[0xe438][0]
                        assert row[0xe438] == tuple(range(first, first+13, 2))
                        assert row[0xe436] == (1,) + tuple(range(first+1, first+12, 2))
                    result[channel, hot, bed, sole] = group
    observed = [tuple(row[0xe438][0] for row in group) for group in result.values()]
    assert observed == [
        (321,236,251), (321,236,251), (334,453,468), (334,449,464),
        (368,481,496), (368,477,492), (381,494,509), (381,490,505),
        (329,236,251), (329,236,251), (380,499,514), (380,495,510),
        (341,454,469), (341,450,465), (392,505,520), (392,501,516)]
    tests = offsets(ins, sites, cost, target)
    assert tests == {(0,0): (140,151), (0,1): (153,164), (1,0): (152,163), (1,1): (165,176)}
    print("TX_HEATER_SPLIT", len(result), "testOffsets", tests, "releaseProof=False", flush=True)
    return result


def offsets(ins, sites, cost, target):
    """CPU ticks before the first/second TOV3 test, conditional on reaching it."""
    from pwm_sample_state import edge_cycles

    def span(*pieces, end=None):
        path = [pc for lo, hi in pieces for pc in range(lo, hi+2, 2) if pc in ins]
        if end is None:
            assert ins[path[-1]][1] == "ret"
            tail = cost("ret")
        else:
            path.append(end)
            tail = 0
        return tail + sum(edge_cycles(ins, cost, target, (p,), (q,)) + 4*(p in sites)
                          for p, q in zip(path, path[1:]))

    for call, entry in ((0xe43a, 0xdbba), (0xe448, 0xd294), (0xe45c, 0x7146),
                        (0x7154, 0x115a0), (0xe478, 0xde4e)):
        assert ins[call][1] == "call" and target(ins[call][2]) == entry
    main = span((0xe438, 0xe44e), (0xe458, 0xe462), (0xe466, 0xe470), (0xe474, 0xe478), end=0xe47c)
    watchdog = span((0xd294, 0xd2ba))
    permit = span((0x7146, 0x714e), (0x7154, 0x7168)) + span((0x115a0, 0x115ae), (0x115b2, 0x115b2))
    before = main + watchdog + permit + span((0xde4e, 0xde52), end=0xde54)
    again = span((0xde54, 0xde54), (0xde5a, 0xde64), end=0xde66)
    assert again == 11
    result = {}
    for hot, bed in ((0, 0), (0, 1), (1, 0), (1, 1)):
        check = span((0xdbba,0xdbc6), (0xdbca,0xdbf0 if hot else 0xdbd8),
                     (0xdbf4,0xdc14 if bed else 0xdbfa), (0xdc1c,0xdc1c))
        result[hot, bed] = before+check, before+check+again
    return result
