#!/usr/bin/env python3
"""Read-only full-CFG PWM diagnostic; no replay-derived execution bound.

Capture the existing irq-mask-cfg PWM DAG, then compose it with a small
sample-state abstraction scoped to each heaterClockSnapshot call.
Keep the original graph and its Timer3 assumptions unchanged. Compute the
original and edge-sensitive costs independently over the full product DAG.
This temporary audit does not replace any qualification or P0 bound.
"""
import argparse
from collections import Counter
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import sys
import time
import zipfile

SAMPLE_MASK = 0x69  # Valid, Reserved, SamplePrevious, ReservationPrevious


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def operands(arg):
    return tuple(s.strip().lower() for s in arg.split(";")[0].split(","))


def edge_cycles(instructions, module, source, successor):
    pc = source[0]
    width, op, arg = instructions[pc]
    following = pc + width
    if op.startswith("br") and op != "break":
        dest = module.target(arg)
        assert successor[0] in (following, dest), (hex(pc), op, successor[0])
        # A DiGraph merges coincident taken/fallthrough edges. Retain the
        # greater cost in that case, regardless of condition information.
        return 2 if successor[0] != following or dest == following else 1
    if op in module.SKIP:
        skipped_width = instructions[following][0]
        assert skipped_width in (2, 4), (hex(pc), skipped_width)
        assert successor[0] in (following, following + skipped_width)
        return 1 if successor[0] == following else 1 + skipped_width // 2
    return module.cost(op)


def edge_cost_checks(module):
    # Different instruction widths, both skip outcomes, and the degenerate
    # conditional branch all have different proof obligations.
    cases = [
        ({0: (2, "brne", "0x08"), 2: (2, "nop", "")}, 2, 1),
        ({0: (2, "brne", "0x08"), 2: (2, "nop", "")}, 8, 2),
        ({0: (2, "brne", "0x02"), 2: (2, "nop", "")}, 2, 2),
    ]
    for op in module.SKIP:
        for width in (2, 4):
            for skip in (False, True):
                ins = {0: (2, op, "r24, 0"), 2: (width, "nop", "")}
                cases.append((ins, 2 + width if skip else 2,
                              1 + width // 2 if skip else 1))
    for ins, successor, expected in cases:
        assert edge_cycles(ins, module, (0,), (successor,)) == expected
    return len(cases)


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


def arithmetic_checks():
    checks = 0
    for initial in range(256):
        value = facts(SAMPLE_MASK, initial)
        for immediate in (0xcc, 0xa7, 4, 0x20, 0x40):
            assert masked_and(value, immediate) == facts(SAMPLE_MASK, initial & immediate)
            assert masked_or(value, immediate) == facts(SAMPLE_MASK, initial | immediate)
            checks += 2
        for bit in (1, 8, 32, 64):
            for required in (False, True):
                result = constrain(value, bit, required)
                assert (result is None) == (bool(initial & bit) != required)
                if result is not None:
                    assert result == value
                checks += 1
        # No initial state is excluded, even contradictory/reserved flags.
        for continuous in (False, True):
            transformed = sample_transform(initial, continuous)
            assert sample_transform(transformed, True) & SAMPLE_MASK == 0
            checks += 1
    return checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True, type=Path)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--board", default="RF2000")
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--networkx-path", type=Path)
    parser.add_argument("--state-limit", type=int, default=2000000)
    args = parser.parse_args()
    if args.networkx_path:
        sys.path.insert(0, str(args.networkx_path))
    sys.path.insert(0, str(args.repo / "tools/task0034"))
    import networkx as nx
    analyzer_path = args.repo / "tools/task0034/irq-mask-cfg.py"
    dependency_names = ("avr_constant.py", "timer1_exclusion.py", "system_register_sites.py", "pwm_event_cost.py")
    analyzer_hash = sha256(analyzer_path.read_bytes())
    dependency_hashes = {name: sha256((analyzer_path.parent / name).read_bytes()) for name in dependency_names}
    spec = importlib.util.spec_from_file_location("pwm_source_inventory", analyzer_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    started = time.monotonic()
    script_hash = sha256(Path(__file__).read_bytes())
    edge_checks = edge_cost_checks(module)
    value_checks = arithmetic_checks()
    captured = {}

    def capture(frame, event, result):
        if event == "return" and frame.f_code.co_name == "masked_bound":
            outer = frame.f_back.f_locals
            if outer.get("v") == 22:
                captured.update({k: outer[k] for k in ("ins", "root", "labels")})
                captured.update(g=frame.f_locals["bounded_mask"],
                                extra=frame.f_locals["extra"])

    with zipfile.ZipFile(args.archive) as z:
        summary = json.loads(z.read("summary.json"))
        assert not summary["failures"]
        prefix = args.board + "/"
        symbols = z.read(prefix + "symbols.txt").decode()
        hal = z.read(prefix + "build/sketch/HAL.cpp").decode()
        symbol_rows = [m for m in re.finditer(
            r"^([0-9a-f]+) ([0-9a-f]+) [bBdD] (.*)$", symbols, re.M)
            if "heaterSampleState" in m[3]]
        assert len(symbol_rows) == 1
        sample_address = int(symbol_rows[0][1], 16) - 0x800000
        sample_count = int(symbol_rows[0][2], 16)
        assert sample_count == {"RF1000": 2, "RF2000": 4, "RF2000v2": 4, "RF2000-X44": 3}[args.board]
        sample_addresses = tuple(range(sample_address, sample_address + sample_count))
        # Match the production CLI's non-circular Timer3 precondition.
        # This graph has constant propagation, but neither a Timer3 wrap
        # bound nor private-memory/sample-state refinement. Even a /1
        # 16-bit timer cannot make two fresh wraps during this whole body.
        unrestricted = module.inventory(z, args.board, True, False, False)[22]
        unrestricted_body = unrestricted["acyclicMaskedBodyCycles"]
        assert unrestricted_body is not None and unrestricted_body < 65536
        assert unrestricted["interruptOpenSites"] == 0
        old_profile = sys.getprofile()
        try:
            sys.setprofile(capture)
            original = module.inventory(z, args.board, True, True, True)[22]
        finally:
            sys.setprofile(old_profile)
        artifact_hashes = {
            "archiveSha256": sha256(args.archive.read_bytes()),
            "elfSha256": sha256(z.read(prefix + "build/Repetier.ino.elf")),
            "halSha256": sha256(hal.encode()),
            "disassemblySha256": sha256(z.read(prefix + "disassembly.txt")),
        }
    graph, ins, root, labels = (captured[k] for k in ("g", "ins", "root", "labels"))
    assert not captured["extra"], "A new bounded cycle requires separate edge-cost handling"
    assert nx.is_directed_acyclic_graph(graph)
    assert root in graph and graph.in_degree(root) == 0
    assert all(not state[-1] for state in graph), "A nested ISR would invalidate writer closure"
    entries = [pc for name, pc in labels.items() if "heaterClockSnapshot(" in name]
    assert len(entries) == 1
    snapshot_pc = entries[0]
    snapshot_calls = sorted({s[0] for s in graph if ins[s[0]][1] in ("call", "rcall")
                             and module.target(ins[s[0]][2]) == snapshot_pc})
    assert len(snapshot_calls) == 1, snapshot_calls
    returns = {pc + ins[pc][0] for pc in snapshot_calls}

    def inside(state):
        return bool(returns.intersection(state[1]))

    region = {s[0] for s in graph if inside(s)}
    sync_entries = {pc for name, pc in labels.items() if "synchronizeHeaterSamples(" in name}
    assert len(sync_entries) == 1
    calls = [(pc, module.target(ins[pc][2])) for pc in region if ins[pc][1] in ("call", "rcall")]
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
    scope_source = hal.split("void synchronizeHeaterSamples() {", 1)[1].split(
        "bool heaterAgeLive(", 1)[0]
    assert "publishHeaterSample" not in scope_source
    direct_sample_stores = [(pc, operands(ins[pc][2])) for pc in region
                            if ins[pc][1] == "sts" and int(operands(ins[pc][2])[0], 0) in sample_addresses]
    assert len(direct_sample_stores) == sample_count * 2
    assert all(aa[1] == "r24" for _, aa in direct_sample_stores)
    print(json.dumps({"stage": "graph-captured", "nodes": len(graph),
                      "edges": graph.number_of_edges(), "sampleCount": sample_count}), flush=True)

    edge_audit = Counter()
    weighted_edges = {}
    for source, successor in graph.edges:
        pc = source[0]
        width, op, arg = ins[pc]
        charge = edge_cycles(ins, module, source, successor)
        weighted_edges[source, successor] = charge
        if op in module.SKIP:
            skipped_width = ins[pc + width][0]
            edge_audit[f"{op}:skip-{skipped_width}-byte:{successor[0] != pc + width}:{charge}-cycles"] += 1
        elif op.startswith("br") and op != "break":
            dest = module.target(arg)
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
            last_charge = module.cost("reti")
            base_final = tuple(max(base_final[i], previous[i] + last_charge) for i in (0, 1))
        for successor in successors:
            charges = (module.cost(ins[source[0]][1]), weighted_edges[source, successor])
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
        elif aa and aa[0] == "r24" and (op in module.WRITES or op in ("mov", "movw", "pop", "adiw", "sbiw", "lpm", "elpm")):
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
                            successor = module.target(arg)
                        elif op == "sts":
                            assert int(aa[0], 0) == address and aa[1] == "r24"
                        else:
                            raise AssertionError((hex(pc), op, arg))
                        source_state = (pc, (scope_return,))
                        target_state = (successor, (scope_return,))
                        shadow = transfer(shadow, source_state, target_state)
                        assert shadow is not None, (hex(start), initial, fully_known, hex(pc))
                        upper_charge += module.cost(op)
                        edge_charge += edge_cycles(ins, module, source_state, target_state)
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
        if stats["productStates"] > args.state_limit:
            raise RuntimeError(f"state limit reached: {dict(stats)}")
        if len(states) > stats["maxShadowsAtBaseNode"]:
            stats["maxShadowsAtBaseNode"] = len(states)
            max_shadow_at = hex(source[0])
        successors = list(graph.successors(source))
        if not successors:
            assert ins[source[0]][1] == "reti"
            last_charge = module.cost("reti")
            for previous in states.values():
                refined_final = tuple(max(refined_final[i], previous[i] + last_charge) for i in (0, 1))
        for successor in successors:
            charges = (module.cost(ins[source[0]][1]), weighted_edges[source, successor])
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
    assert all(refined_final[i] <= base_final[i] for i in (0, 1))
    assert refined_final[1] <= refined_final[0]
    assert analyzer_hash == sha256(analyzer_path.read_bytes()), "analyzer changed during calculation"
    assert dependency_hashes == {name: sha256((analyzer_path.parent / name).read_bytes()) for name in dependency_names}
    assert script_hash == sha256(Path(__file__).read_bytes()), "analysis script changed during calculation"
    result = {
        "sourceSha": summary["sha"], "board": args.board, "archive": str(args.archive),
        **artifact_hashes,
        "analyzerSha256": analyzer_hash,
        "analysisScriptSha256": script_hash,
        "analysisModuleHashes": dependency_hashes,
        "networkxVersion": nx.__version__, "originalInventory": original,
        "timer3WrapPrerequisite": {
            "unrestrictedBodyCycles": unrestricted_body,
            "noTimer3WrapTracking": not unrestricted["timer3WrapTracking"],
            "noPrivateMemoryTracking": not unrestricted["pwmOwnedMemoryDiagnostic"],
            "interruptOpenSites": unrestricted["interruptOpenSites"],
            "requiredUpperExclusive": 65536,
            "passed": unrestricted_body < 65536,
        },
        "originalGraph": {"nodes": len(graph), "edges": graph.number_of_edges(),
                          "upperCostBodyCycles": base_final[0], "edgeCostBodyCycles": base_final[1]},
        "sampleCoherentFullGraph": {"upperCostBodyCycles": refined_final[0],
                                    "edgeCostBodyCycles": refined_final[1],
                                    **dict(stats), "maxShadowsPc": max_shadow_at},
        "scope": {"snapshotCalls": [hex(pc) for pc in snapshot_calls],
                  "synchronizationCalls": [hex(pc) for pc, _ in sorted(calls)],
                  "sampleAddresses": [hex(pc) for pc in sample_addresses],
                  "indirectStores": [[hex(pc), op, aa] for pc, op, aa in indirect_stores],
                  "sampleStores": [[hex(pc), aa] for pc, aa in sorted(direct_sample_stores)]},
        "edgeAudit": dict(sorted(edge_audit.items())),
        "prunedBranchCounts": dict(sorted(pruned_pcs.items())),
        "checks": {"syntheticBranchAndSkipCases": edge_checks, "sampleArithmeticChecks": value_checks,
                   "linkedSampleFragmentCases": fragment_cases, "linkedSampleFragmentMaxima": dict(fragment_maxima)},
        "premises": [
            "All original combined constant_pwm, timer3_wrap and pwm_owned_memory premises remain in force.",
            "Valid C++ object accesses and valid ABI/stack storage: caller-local now and push/pop do not alias the private sample array.",
            "No nested interrupt during this PWM graph (I remains zero at every reached node); no asynchronous SRAM writer.",
            "Only the inspected sample-array LDS/STS modify or read its four tracked bits within the one heaterClockSnapshot call.",
            "Every initial sample byte is admitted; only bits 0,3,5,6 are tracked and facts are forgotten when snapshot returns.",
            "No ADC publication is between these nested synchronization calls; all later ADC states and paths remain unconstrained by this refinement.",
            "Initially set TOV3 plus at most one new wrap remains allowed exactly as in the original graph; no prescaler-phase or ideal-ADC premise is added.",
            "Edge costs use AVR conditional branch 1/2 cycles and skip 1/2/3 cycles by actual next-instruction width; merged equal-target branch edges retain 2.",
            "Vector entry, interrupt acceptance and resumed-foreground costs are not part of these body-cycle figures.",
        ],
        "remainingOverapproximation": [
            "BatchPrevious/BatchValid are not propagated by this diagnostic.",
            "Part-fan counter and fan-kickstart cross-branch coherence is not propagated.",
            "Timer3 compare/TCNT/TOV temporal correlations and shared prescaler phase are not resolved.",
            "Unknown data and hardware branches beyond the four sample bits remain conservative.",
        ],
        "elapsedSeconds": round(time.monotonic() - started, 3),
        "releaseProof": False,
    }
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"output": str(args.output), "original": result["originalGraph"],
                      "sampleCoherent": result["sampleCoherentFullGraph"],
                      "elapsedSeconds": result["elapsedSeconds"]}), flush=True)


if __name__ == "__main__":
    main()
