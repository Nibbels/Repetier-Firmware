"""Refine two ADC classes by the actual COMPB stores and key paths.

Bits 0..3 retain the original PWM event identities. Never apply the
no-key price to a warm run with key scanning enabled. The powered
fixture seeds the heater phase at 204, so a publication on every 32nd
invocation includes the key scan if all conversions complete.
"""

TEMPERATURE, SCAN, OUTSIDE, OFF_EDGE = 16, 32, 64, 128

# Pinned RF2000-X44 observer filter for the no-tick mask 12 row.
# Include the original healthy exclusions and the no-sync condition.
# Recheck against the actual linked sites each time the graph runs.
X44_EXCLUDED = (
    0x1220A,
    0x1244A,
    0x1245C,
    0x12468,
    0x1247E,
    0x124D8,
    0x1252A,
    0x12590,
    0x12744,
    0x12750,
    0x1275E,
    0x12768,
    0x12776,
    0x12784,
    0x12792,
    0x1279C,
    0x127B0,
    0x127BC,
    0x127C8,
    0x127D4,
    0x127E6,
    0x12822,
    0x12828,
    0x128D8,
    0x128E4,
)
# CPSE equality paths, even when full duty suppresses the physical edge.
X44_OFF_EDGE = (0x1255E, 0x12570)


def prices(analyze, z, board, graph, root, ins, cost, target, q, windows):
    """Keep the original table projection and three extra conditional tables."""
    from pwm_sample_state import operands

    pcs = {u[0] for u in graph}
    events = q["eventCostDiagnostic"]["eventSites"]
    key = int(events["keyScan"], 16)

    def sites(tag, opcode):
        return [p for p in pcs if ins[p][1] == opcode and tag in ins[p][2]]

    def only(parent, child):
        assert {v[0] for u in graph if u[0] == child for v in graph.pred[u]} == {parent}

    # Count the actual stores, independent of the flag on entry. The 196th
    # service's feature-only store is permitted even in the no-tick class.
    (temp,) = sites("temperatureTick", "sts")
    (scan,) = sites("scanTick", "sts")
    for p, tag in ((temp, "counter100Periodical"), (scan, "counter10Periodical")):
        assert operands(ins[p][2])[1] == "r24"
        assert ins[p - 2][1] == "ldi" and operands(ins[p - 2][2]) == ("r24", "0x01")
        assert p - 6 in sites(tag, "sts") and operands(ins[p - 6][2])[1] == "r1"
        only(p - 2, p)
        only(p - 6, p - 2)
    assert ins[temp - 18][1] == "cpi" and operands(ins[temp - 18][2]) == ("r24", "0x87")
    assert ins[temp - 16][1] == "sbci" and operands(ins[temp - 16][2]) == ("r25", "0x01")
    assert ins[temp - 14][1] == "brge" and target(ins[temp - 14][2]) == temp - 10
    only(temp - 14, temp - 10)
    only(temp - 10, temp - 6)
    (counter,) = sites("counter10Periodical", "lds")
    assert ins[counter + 6][1] == "cpi" and operands(ins[counter + 6][2]) == ("r24", "0x27")
    assert ins[counter + 8][1] == "brlt"
    assert ins[counter + 10][1] == "rjmp" and target(ins[counter + 10][2]) == scan - 6
    only(counter + 10, scan - 6)

    # For the released-key class, mark every departure from the specified
    # path. Never remove an edge or turn it into a terminal. Pin the
    # assumptions to the sites on the reviewed builds.
    outside = set()

    def mark(parent, child):
        only(parent, child)
        outside.add(child)

    # A zero synchronization count by itself does not exclude taking
    # the retry jump in the abstract graph. Require TOV3 clear throughout.
    (flag,) = [p for p in sites("0x18, 0", "sbic") if ins[p + 2][1] == "rjmp"]
    mark(flag, flag + 2)

    # X24 demand zero. The low output instruction can have other
    # predecessors, so test the jump immediately after the duty load.
    (fan,) = [p for p in sites("requestedDuty", "lds") if ins[p + 4][1:] == ("cpse", "r24, r1")]
    assert ins[fan + 6][1] == "rjmp" and ins[fan + 8][1] == "cbi"
    assert operands(ins[fan + 8][2]) == ("0x02", "5")
    assert all(dict(u[4]).get(1) == 0 for u in graph if u[0] == fan + 4)
    only(fan, fan + 4)
    mark(fan + 4, fan + 6)

    # All eleven active-low keys read HIGH. The count stays below two,
    # lastButtonAction is zero and jogKeys_.braking() is false.
    (brake,) = sites("hasStoppableDirectMove()", "call")
    (edge,) = [p for p in sites("<millis>", "call") if key < p < brake]
    assert ins[edge - 2][1] == ins[brake - 2][1] == "breq"
    assert ins[edge - 4][1:] == ("cpc", "r15, r17")
    assert ins[brake - 4][1:] == ("and", "r24, r24")
    mark(edge - 2, edge)
    mark(brake - 2, brake)
    reads = sorted(
        p for p in pcs if key < p < edge and ins[p][1] in ("sbis", "sbic", "sbrc", "sbrs")
    )
    assert [ins[p][1] for p in reads] == ["sbis", "sbic", "sbrc", "sbic"] + ["sbrc"] * 7
    for p in reads:
        assert ins[p + 2][1] == "rjmp"
        mark(p, p + (2 if ins[p][1] == "sbis" else 4))
    count = key + 0x5C
    assert ins[count - 2][1] == "cpi" and operands(ins[count - 2][2]) == ("r24", "0x02")
    assert ins[count][1] == "brcs"
    mark(count, count + 2)

    tags = {temp: TEMPERATURE, scan: SCAN, **dict.fromkeys(outside, OUTSIDE)}
    if board == "RF2000-X44":
        blocked = set(tags)
        for tag in (
            "failHeaterLease()",
            "PrintLine::stopDirectMove()",
            "synchronizeHeaterSamples()",
        ):
            blocked.update(sites(tag, "call"))
        assert tuple(sorted(blocked)) == X44_EXCLUDED
    # At a plateau the *latched* pwm_pos_set values all differ from
    # the old heater phase. The grant's requestedDuty alone cannot
    # establish this. Tag the equality arm, including the full-duty
    # exception where the CBI is absent despite equality.
    hits = []
    for p in sorted(sites("pwm_count_heater", "lds")):
        if ins[p + 4][1:] != ("cpse", "r24, r25"):
            continue
        i = len(hits)
        symbol = "pwm_pos_set" + (f"+{i:#x}" if i else "")
        assert ins[p - 4][1] == "lds" and f"::{symbol}>" in ins[p - 4][2]
        assert operands(ins[p - 4][2])[0] == "r24" and operands(ins[p][2])[0] == "r25"
        assert ins[p + 6][1] == "rjmp"
        assert ins[p + 8][1] == "cpi" and operands(ins[p + 8][2]) == ("r24", "0xfe")
        only(p - 4, p)
        only(p, p + 4)
        only(p + 4, p + 8)
        hits.append(p + 8)
    assert len(hits) == (2 if board in ("RF1000", "RF2000-X44") else 3)
    if board == "RF2000-X44":
        assert tuple(hits) == X44_OFF_EDGE
    assert not set(tags).intersection(hits)
    tags.update(dict.fromkeys(hits, OFF_EDGE))
    profile = {}
    tables = analyze(
        z,
        board,
        graph,
        root,
        ins,
        cost,
        target,
        q,
        stream={"sites": lambda *_: tags},
        profile=profile,
    )
    labels = {"none": 0, "temperature": TEMPERATURE, "scan": SCAN, "both": TEMPERATURE | SCAN}
    # Both require an ADC publication, no compensation or heater frame
    # and zero Timer3 synchronization calls. Only mask 12 applies the
    # extra conditions above. No ADC raw or channel exclusion.
    for name, mask, ignore in (
        ("ticks", 4, OUTSIDE | OFF_EDGE),
        ("keys", 12, OFF_EDGE),
        ("plateau", 12, 0),
    ):
        row = {}
        for label, tick in labels.items():
            row[label] = max(
                v for (m, n), v in profile.items() if not n and (m & ~ignore) == (mask | tick)
            )
        assert [x - row["none"] for x in row.values()] == [0, 10, 6, 16]
        assert name not in windows
        windows[name] = row
    assert windows["ticks"]["both"] == tables[0][4]
    assert windows["keys"]["none"] == tables[0][4] + 2
    assert windows["keys"]["both"] < tables[0][12]
    assert all(windows["plateau"][k] < windows["keys"][k] for k in labels)
    print("ADC_PHASE", board, windows["ticks"], windows["keys"], "releaseProof=False", flush=True)
    return tables
