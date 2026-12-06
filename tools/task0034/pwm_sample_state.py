"""Conditional linked PWM sample-state and branch-edge cost diagnostic.

Compose the existing constant/wrap/private-scalar DAG with four sample bits
per heater, scoped to one heaterClockSnapshot call. Every entry byte is
unknown; facts are discarded on return. No measured replay maximum becomes
a bound. The caller must separately establish the unrestricted one-wrap
prerequisite before consuming this conditional result.
"""
from collections import Counter
import hashlib
import re

import networkx as nx

SAMPLE_MASK = 0x69  # Valid, Reserved, SamplePrevious, ReservationPrevious
SKIP = ("sbrc", "sbrs", "sbic", "sbis", "cpse")
WRITES = set("adc add and andi asr bld com dec eor inc in ld ldd ldi lds lsl lsr neg or ori ror sbc sbci ser sub subi swap clr rol".split())


def operands(arg):
    return tuple(s.strip().lower() for s in arg.split(";")[0].split(","))


def edge_cycles(instructions, cost, target, source, successor):
    pc = source[0]
    width, op, arg = instructions[pc]
    following = pc + width
    if op.startswith("br") and op != "break":
        dest = target(arg)
        assert successor[0] in (following, dest), (hex(pc), op, successor[0])
        # A DiGraph merges coincident taken/fallthrough edges. Retain the
        # greater cost in that case, regardless of condition information.
        return 2 if successor[0] != following or dest == following else 1
    if op in SKIP:
        skipped_width = instructions[following][0]
        assert skipped_width in (2, 4), (hex(pc), skipped_width)
        assert successor[0] in (following, following + skipped_width)
        return 1 if successor[0] == following else 1 + skipped_width // 2
    return cost(op)


def facts(known_mask, value):
    known_mask &= SAMPLE_MASK
    return (known_mask << 8) | (value & known_mask)


def constrain(value, bit, required):
    mask, bits = value >> 8, value & 0xff
    if mask & bit and bool(bits & bit) != required:
        return None
    return facts(mask | bit, (bits | bit) if required else (bits & ~bit))


def masked_and(value, immediate):
    return facts((value >> 8) | (~immediate & 0xff), value & immediate)


def masked_or(value, immediate):
    return facts((value >> 8) | immediate, (value & 0xff) | immediate)


def sample_transform(value, continuous):
    if not continuous:
        return value & 4
    if value & 32:
        value &= ~(1 | 2 | 16 | 32)
    elif value & 1:
        value |= 32
    if value & 64:
        value &= ~(8 | 16 | 64)
    elif value & 8:
        value |= 64
    return value & 0xff


def timer3_prerequisite(unrestricted):
    """Require a non-circular, non-nesting bound before one-wrap refinement."""
    assert unrestricted["constantTracking"] is True
    assert unrestricted["timer3WrapTracking"] is False
    assert unrestricted["pwmOwnedMemoryDiagnostic"] is False
    assert unrestricted["interruptOpenSites"] == 0
    assert unrestricted["unresolvedMaskedCycles"] == 0
    upper = unrestricted["acyclicMaskedBodyCycles"]
    assert type(upper) is int and 0 < upper < 65536
    return dict(unrestrictedBodyCycles=upper, noTimer3WrapTracking=True,
                noPrivateMemoryTracking=True, interruptOpenSites=0,
                requiredUpperExclusive=65536, passed=True)


def diagnostic(z, prefix, graph, root, ins, labels, cost, target):
    """Analyze a fully masked, constant/wrap/private-scalar PWM DAG.

    This API does not claim that its one-wrap prerequisite has been proved.
    The CLI attaches timer3_prerequisite() from a separate unrestricted run;
    consumers must require that evidence, not infer it from this result.
    """
    board = prefix.rstrip("/")
    symbols = z.read(prefix + "symbols.txt").decode()
    hal = z.read(prefix + "build/sketch/HAL.cpp").decode()
    symbol_rows = [m for m in re.finditer(
        r"^([0-9a-f]+) ([0-9a-f]+) [bBdD] (.*)$", symbols, re.M)
        if "heaterSampleState" in m[3]]
    assert len(symbol_rows) == 1
    sample_address = int(symbol_rows[0][1], 16) - 0x800000
    sample_count = int(symbol_rows[0][2], 16)
    assert sample_count == {"RF1000": 2, "RF2000": 4, "RF2000v2": 4, "RF2000-X44": 3}[board]
    assert sample_address >= 0x200
    sample_addresses = tuple(range(sample_address, sample_address + sample_count))
    assert nx.is_directed_acyclic_graph(graph)
    assert root in graph and graph.in_degree(root) == 0
    assert all(not state[-1] for state in graph), "A nested ISR would invalidate writer closure"
    entries = [pc for name, pc in labels.items() if "heaterClockSnapshot(" in name]
    assert len(entries) == 1
    snapshot_pc = entries[0]
    snapshot_calls = sorted({s[0] for s in graph if ins[s[0]][1] in ("call", "rcall")
                             and target(ins[s[0]][2]) == snapshot_pc})
    assert len(snapshot_calls) == 1, snapshot_calls
    returns = {pc + ins[pc][0] for pc in snapshot_calls}

    def inside(state):
        return bool(returns.intersection(state[1]))

    region = {s[0] for s in graph if inside(s)}
    sync_entries = {pc for name, pc in labels.items() if "synchronizeHeaterSamples(" in name}
    assert len(sync_entries) == 1
    calls = [(pc, target(ins[pc][2])) for pc in region if ins[pc][1] in ("call", "rcall")]
    assert all(dest in sync_entries for _, dest in calls), calls
    indirect_stores = [(pc, ins[pc][1], operands(ins[pc][2]))
                       for pc in sorted(region) if ins[pc][1] in ("st", "std")]
    assert all((op, aa) in (("st", ("y", "r24")), ("std", ("y+1", "r25")))
               for _, op, aa in indirect_stores), indirect_stores
    assert len(indirect_stores) == 4
    # All data-memory writes in this scope are now accounted for: explicit
    # byte STS, the four caller-local stores above, and ABI push/pop/call
    # frames. In particular a write into the register file must not silently
    # change r24 while its abstract value survives.
    assert all(int(operands(ins[pc][2])[0], 0) >= 0x200
               for pc in region if ins[pc][1] == "sts")
    assert not any(ins[pc][1] in ("sbi", "cbi") for pc in region)
    assert all(operands(ins[pc][2]) == ("0x18", "r24")
               for pc in region if ins[pc][1] == "out")
    # The snapshot's argument is caller-local uint16_t now, immediately
    # passed from Y+1. The inspected C++ function stores no other pointer.
    for pc in snapshot_calls:
        assert ins[pc - 4][1] == "movw" and operands(ins[pc - 4][2]) == ("r24", "r28")
        assert ins[pc - 2][1] == "adiw" and operands(ins[pc - 2][2]) == ("r24", "0x01")
    # Keep Y tied to that caller-local pointer until the snapshot returns.
    # Store syntax alone would not exclude a later Y reassignment/alias.
    for offset, op, aa in ((0, "push", ("r28",)), (2, "push", ("r29",)),
                           (4, "movw", ("r28", "r24"))):
        assert ins[snapshot_pc + offset][:2] == (2, op)
        assert operands(ins[snapshot_pc + offset][2]) == aa
    snapshot_exit, = {s[0] for s in graph if inside(s) and s[1][-1] in returns
                     and ins[s[0]][1] == "ret"}
    for offset, reg in ((4, "r29"), (2, "r28")):
        assert ins[snapshot_exit - offset][:2] == (2, "pop")
        assert operands(ins[snapshot_exit - offset][2]) == (reg,)
    y_writers = set()
    for pc in region:
        _, op, arg = ins[pc]
        aa = operands(arg)
        if aa[0] in ("r28", "r29") and op in WRITES | {"mov", "movw", "pop", "adiw", "sbiw", "lpm", "elpm"}:
            y_writers.add(pc)
        assert not (op in ("ld", "st", "lpm", "elpm") and
                    any(value in ("y+", "-y") for value in aa)), (hex(pc), op, aa)
    assert y_writers == {snapshot_pc + 4, snapshot_exit - 4, snapshot_exit - 2}
    scope_source = hal.split("void synchronizeHeaterSamples() {", 1)[1].split(
        "bool heaterAgeLive(", 1)[0]
    assert "publishHeaterSample" not in scope_source
    direct_sample_stores = [(pc, operands(ins[pc][2])) for pc in region
                            if ins[pc][1] == "sts" and int(operands(ins[pc][2])[0], 0) in sample_addresses]
    assert len(direct_sample_stores) == sample_count * 2
    assert all(aa[1] == "r24" for _, aa in direct_sample_stores)
    edge_audit = Counter()
    weighted_edges = {}
    for source, successor in graph.edges:
        pc = source[0]
        width, op, arg = ins[pc]
        charge = edge_cycles(ins, cost, target, source, successor)
        weighted_edges[source, successor] = charge
        if op in SKIP:
            skipped_width = ins[pc + width][0]
            edge_audit[f"{op}:skip-{skipped_width}-byte:{successor[0] != pc + width}:{charge}-cycles"] += 1
        elif op.startswith("br") and op != "break":
            dest = target(arg)
            mode = "merged" if dest == pc + width else ("taken" if successor[0] == dest else "fallthrough")
            edge_audit[f"{op}:{mode}:{charge}-cycles"] += 1
    order = list(nx.topological_sort(graph))

    # Independent maxima for the two cost functions on precisely the
    # original full graph. The product below repeats both, with state.
    base = {root: (0, 0)}
    base_final = (-1, -1)
    for source in order:
        if source not in base:
            continue
        previous = base[source]
        successors = list(graph.successors(source))
        if not successors:
            assert ins[source[0]][1] == "reti"
            last_charge = cost("reti")
            base_final = tuple(max(base_final[i], previous[i] + last_charge) for i in (0, 1))
        for successor in successors:
            charges = (cost(ins[source[0]][1]), weighted_edges[source, successor])
            candidate = tuple(previous[i] + charges[i] for i in (0, 1))
            old = base.get(successor, (-1, -1))
            base[successor] = tuple(max(old[i], candidate[i]) for i in (0, 1))

    empty = (0,) * sample_count + (-1,)
    # Return None to reject an inconsistent edge. Outside the tracked
    # scope use (), keeping an empty product state distinct from rejection.
    def transfer(shadow, source, successor):
        source_inside, target_inside = inside(source), inside(successor)
        if not source_inside:
            return empty if target_inside else ()
        assert len(shadow) == sample_count + 1
        values = list(shadow)
        active = values[-1]
        pc = source[0]
        width, op, arg = ins[pc]
        aa = operands(arg)
        if op in ("sbrs", "sbrc") and aa[0] == "r24" and active >= 0:
            bit = 1 << int(aa[1], 0)
            assert bit & SAMPLE_MASK
            skipped = successor[0] != pc + width
            required = skipped if op == "sbrs" else not skipped
            active = constrain(active, bit, required)
            if active is None:
                return None
        elif op == "lds" and aa[0] == "r24":
            address = int(aa[1], 0)
            active = values[sample_addresses.index(address)] if address in sample_addresses else -1
        elif op in ("andi", "ori") and aa[0] == "r24" and active >= 0:
            active = (masked_and if op == "andi" else masked_or)(active, int(aa[1], 0))
        elif op == "sts" and int(aa[0], 0) in sample_addresses:
            assert aa[1] == "r24" and active >= 0, (hex(pc), aa, shadow)
            values[sample_addresses.index(int(aa[0], 0))] = active
        elif aa and aa[0] == "r24" and (op in WRITES or op in ("mov", "movw", "pop", "adiw", "sbiw", "lpm", "elpm")):
            # Unsupported register computations forget facts; they cannot
            # strengthen the bound. A subsequent sample store then fails
            # closed above unless another supported sample load occurred.
            active = -1
        values[-1] = active
        return tuple(values) if target_inside else ()

    # Independently execute every actual linked one-byte transform for all
    # 256 inputs. Check both fully known and initially unknown shadow facts
    # against the complete C++ transform, rather than only testing our
    # masked arithmetic helpers. No cycle maximum from this check is used
    # to replace any part of the full product-DAG calculation.
    fragment_cases = 0
    fragment_maxima = Counter()
    fragment_costs = {}
    scope_return = next(iter(returns))
    for address in sample_addresses:
        starts = sorted(pc for pc in region if ins[pc][1] == "lds"
                        and operands(ins[pc][2])[0] == "r24"
                        and int(operands(ins[pc][2])[1], 0) == address)
        assert len(starts) == 2
        for start in starts:
            following = start + ins[start][0]
            continuous = not (ins[following][1] == "andi" and int(operands(ins[following][2])[1], 0) == 4)
            for initial in range(256):
                for fully_known in (False, True):
                    shadow = list(empty)
                    if fully_known:
                        shadow[sample_addresses.index(address)] = facts(SAMPLE_MASK, initial)
                    shadow = tuple(shadow)
                    pc, concrete = start, initial
                    upper_charge = edge_charge = 0
                    for _ in range(24):
                        width, op, arg = ins[pc]
                        aa = operands(arg)
                        successor = pc + width
                        if op == "lds":
                            assert pc == start
                        elif op == "andi":
                            assert aa[0] == "r24"
                            concrete &= int(aa[1], 0)
                        elif op == "ori":
                            assert aa[0] == "r24"
                            concrete |= int(aa[1], 0)
                        elif op in ("sbrs", "sbrc"):
                            assert aa[0] == "r24"
                            is_set = bool(concrete & (1 << int(aa[1], 0)))
                            if is_set == (op == "sbrs"):
                                successor += ins[successor][0]
                        elif op == "rjmp":
                            successor = target(arg)
                        elif op == "sts":
                            assert int(aa[0], 0) == address and aa[1] == "r24"
                        else:
                            raise AssertionError((hex(pc), op, arg))
                        source_state = (pc, (scope_return,))
                        target_state = (successor, (scope_return,))
                        shadow = transfer(shadow, source_state, target_state)
                        assert shadow is not None, (hex(start), initial, fully_known, hex(pc))
                        upper_charge += cost(op)
                        edge_charge += edge_cycles(ins, cost, target, source_state, target_state)
                        if op == "sts":
                            assert concrete == sample_transform(initial, continuous)
                            result = shadow[sample_addresses.index(address)]
                            assert result == facts(SAMPLE_MASK, concrete)
                            fragment_cases += 1
                            kind = "continuous" if continuous else "discontinuous"
                            fragment_maxima[kind + "UpperCycles"] = max(fragment_maxima[kind + "UpperCycles"], upper_charge)
                            fragment_maxima[kind + "EdgeCycles"] = max(fragment_maxima[kind + "EdgeCycles"], edge_charge)
                            fragment_costs[address, continuous, initial] = (upper_charge, edge_charge)
                            break
                        pc = successor
                    else:
                        raise AssertionError("sample transform did not reach its store")
    pair_maxima = [0, 0]
    for address in sample_addresses:
        for initial in range(256):
            second = sample_transform(initial, True)
            first_cost = fragment_costs[address, True, initial]
            second_cost = fragment_costs[address, True, second]
            pair_maxima = [max(pair_maxima[i], first_cost[i] + second_cost[i]) for i in (0, 1)]
    fragment_maxima["twoContinuousCoherentUpperCycles"] = pair_maxima[0]
    fragment_maxima["twoContinuousCoherentEdgeCycles"] = pair_maxima[1]

    pending = {root: {(): (0, 0)}}
    refined_final = (-1, -1)
    stats = Counter()
    max_shadow_at = None
    pruned_pcs = Counter()
    for source in order:
        states = pending.pop(source, {})
        if not states:
            continue
        stats["reachableBaseNodes"] += 1
        stats["productStates"] += len(states)
        if stats["productStates"] > 2_000_000:
            raise RuntimeError(f"state limit reached: {dict(stats)}")
        if len(states) > stats["maxShadowsAtBaseNode"]:
            stats["maxShadowsAtBaseNode"] = len(states)
            max_shadow_at = hex(source[0])
        successors = list(graph.successors(source))
        if not successors:
            assert ins[source[0]][1] == "reti"
            last_charge = cost("reti")
            for previous in states.values():
                refined_final = tuple(max(refined_final[i], previous[i] + last_charge) for i in (0, 1))
        for successor in successors:
            charges = (cost(ins[source[0]][1]), weighted_edges[source, successor])
            target_states = pending.setdefault(successor, {})
            for shadow, previous in states.items():
                updated = transfer(shadow, source, successor)
                stats["productEdgeAttempts"] += 1
                if updated is None:
                    stats["inconsistentEdgesPruned"] += 1
                    pruned_pcs[hex(source[0])] += 1
                    continue
                candidate = tuple(previous[i] + charges[i] for i in (0, 1))
                old = target_states.get(updated, (-1, -1))
                target_states[updated] = tuple(max(old[i], candidate[i]) for i in (0, 1))
                stats["productEdgeAdmissions"] += 1
    assert not pending
    assert 0 < base_final[1] <= base_final[0]
    assert 0 < refined_final[1] <= refined_final[0], "No complete feasible PWM path"
    assert all(refined_final[i] <= base_final[i] for i in (0, 1))
    return {
        "originalGraph": {"nodes": len(graph), "edges": graph.number_of_edges(),
                          "upperCostBodyCycles": base_final[0],
                          "edgeCostBodyCycles": base_final[1]},
        "sampleCoherentFullGraph": {"upperCostBodyCycles": refined_final[0],
                                    "edgeCostBodyCycles": refined_final[1],
                                    **dict(stats), "maxShadowsPc": max_shadow_at},
        "scope": {"snapshotCalls": [hex(pc) for pc in snapshot_calls],
                  "synchronizationCalls": [hex(pc) for pc, _ in sorted(calls)],
                  "sampleAddresses": [hex(pc) for pc in sample_addresses],
                  "sourceSpanSha256": hashlib.sha256(scope_source.encode()).hexdigest(),
                  "snapshotPointerWriters": [hex(pc) for pc in sorted(y_writers)],
                  "indirectStores": [[hex(pc), op, aa] for pc, op, aa in indirect_stores],
                  "sampleStores": [[hex(pc), aa] for pc, aa in sorted(direct_sample_stores)]},
        "edgeAudit": dict(sorted(edge_audit.items())),
        "prunedBranchCounts": dict(sorted(pruned_pcs.items())),
        "checks": {"linkedSampleFragmentCases": fragment_cases,
                   "linkedSampleFragmentMaxima": dict(fragment_maxima)},
        "premises": [
            "Existing constant, Timer3 one-new-wrap and private-scalar ownership premises remain required.",
            "The independent unrestricted Timer3 prerequisite must be attached before consuming this result.",
            "Valid C++ object accesses and ABI/stack storage; caller-local now and stack do not alias the sample array.",
            "No nested interrupt or asynchronous SRAM writer in the fully masked PWM graph.",
            "Every initial sample byte is admitted; only bits 0,3,5,6 are tracked within one snapshot.",
            "No ADC publication between nested synchronization calls; later ADC paths remain unconstrained.",
            "An initially set TOV3 and one later wrap remain allowed; no prescaler-phase or ideal-ADC premise is added.",
            "Entry, interrupt acceptance and resumed-foreground costs are excluded from the body cost.",
        ],
        "remainingOverapproximation": [
            "BatchPrevious/BatchValid, fan counters and fan kickstart are not correlated.",
            "Timer3 compare/TCNT/TOV temporal relations and shared prescaler phase are unresolved.",
            "Unknown data and hardware branches beyond the four sample bits remain conservative.",
        ],
        "includesReti": True,
        "includesVectorEntry": False,
        "includesResumedInstructionAfterReti": False,
        "releaseProof": False,
    }
