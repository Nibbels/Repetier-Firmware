"""Path-sensitive conditional bound for the reviewed Timer1 loop cuts.

Unlike the coarse SCC envelope, retain the actual entry, exit and feedback
state. Only connected execution fragments can be added. Path tags describe
linked work actually visited, not assumptions about unconstrained data.
The pre-existing loop witness validation remains mandatory.
"""
import re
from collections import defaultdict
import networkx as nx


def merge(dst, src, charge=0, tag=0):
    for key, value in src.items():
        key |= tag
        value += charge
        if value > dst.get(key, -1):
            dst[key] = value


class Plan:
    def __init__(self, graph, cuts):
        self.parts = []
        self.exhaustions = {}
        components = list(nx.strongly_connected_components(graph))
        index = {x:i for i,c in enumerate(components) for x in c}
        condensed = nx.condensation(graph, components)
        for k in nx.topological_sort(condensed):
            members = components[k]
            outside = [(x,y) for x in members for y in graph.successors(x)
                       if index[y] != k]
            x = next(iter(members))
            if len(members) == 1 and not graph.has_edge(x,x):
                self.parts.append((x,None,None,None,outside))
                continue
            sub = graph.subgraph(members)
            found = [(x,y,cuts[x[0],y[0]]) for x,y in sub.edges
                     if (x[0],y[0]) in cuts]
            assert found, "unbounded path component"
            priority = min(w["priority"] for x,y,w in found)
            chosen = [(x,y,w) for x,y,w in found if w["priority"] == priority]
            assert len({(x[0],y[0],x[1]) for x,y,w in chosen}) == 1
            edges = [(x,y) for x,y,w in chosen]
            reduced = sub.copy()
            reduced.remove_edges_from(edges)
            w = chosen[0][2]
            if "exitTest" in w:
                # The completed-slot feedback increments the signed counter
                # exactly once. At the assumed maximum, CP/BRGE must exit;
                # no additional rejected or partially executed slot exists.
                # Require the actual linked topology, not a guessed target.
                mapping = {}
                test_pc, exit_pc, body_pc = (int(w[k],16) for k in
                    ("exitTest","exitTarget","fallthrough"))
                for y in {y for x,y in edges}:
                    tests = tuple(sub.successors(y))
                    assert tests and all(t[0] == test_pc for t in tests)
                    for t in tests:
                        succ = tuple(graph.successors(t))
                        assert {u[0] for u in succ} == {exit_pc,body_pc}
                        assert all((u not in members) == (u[0] == exit_pc) for u in succ)
                    mapping[y] = tests
                self.exhaustions[w["from"]] = mapping
            self.parts.append((members,Plan(reduced,cuts),edges,w,outside))

    def run(self, seeds, charges, tags, group, reset_at=frozenset()):
        # Seeds are costs before executing a state; result costs include
        # that state's instruction. No entry/exit cost is charged twice.
        # A reset is an eligible instruction boundary, before the next
        # instruction executes. With no reset the original full-path
        # charge is identical. Max and reset commute at path merges.
        def execute(dst, before, state):
            if state in reset_at:
                before={mask:0 for mask in before}
            merge(dst,before,charges[state],tags.get(state[0],0))
        pending = defaultdict(dict)
        for x,v in seeds.items():
            merge(pending[x],v)
        result = {}
        for members,inner,edges,w,outside in self.parts:
            if inner is None:
                x = members
                if x not in pending:
                    continue
                after = {}
                execute(after,pending.pop(x),x)
                local = {x:after}
            else:
                start = {x:pending.pop(x) for x in members if x in pending}
                if not start:
                    continue
                local = defaultdict(dict)
                count = group if w["role"] == "queuePulse" else w["backedgeBudget"]
                for i in range(count+1):
                    if i == count and i and "exitTest" in w:
                        # All incoming seeds are actual completed-slot
                        # feedback targets. Charge only the final CP/BRGE.
                        # Prior iterations retain both early exit and body.
                        mapping = self.exhaustions[w["from"]]
                        end = defaultdict(dict)
                        for x,v in start.items():
                            assert x in mapping
                            compared = {}
                            execute(compared,v,x)
                            for t in mapping[x]:
                                execute(end[t],compared,t)
                    else:
                        end = inner.run(start,charges,tags,group,reset_at)
                    for x,v in end.items():
                        merge(local[x],v)
                    if i == count:
                        break
                    start = defaultdict(dict)
                    for x,y in edges:
                        if x in end:
                            merge(start[y],end[x])
                    if not start:
                        break
            result.update(local)
            for x,y in outside:
                if x in local:
                    merge(pending[y],local[x])
        assert not pending, "seed outside reachable plan"
        return result


def self_test():
    # A cached load must belong to this executor and cover the exact
    # four-byte period, even when the period setter is never entered.
    owner = lambda pc: "long StepExecutor::performMove<(unsigned char)1>(PrintLine*)"
    symbol = "00800222 00000004 d StepExecutor::stepIntervalTicks"
    loads = {i*4:(4, "lds", f"r{i}, 0x{0x222+i:X}") for i in range(4)}
    assert set(queued_reuse_sites(set(loads), loads, owner, symbol)) == set(loads)
    for code, name, nm in (
            ({pc:v for pc,v in loads.items() if pc}, owner, symbol),
            ({**loads, 16:loads[0]}, owner, symbol),
            (loads, lambda pc: "StepExecutor::armQueuedEnergy(PrintLine&)", symbol),
            (loads, owner, symbol.replace("00000004", "00000002")),
            (loads, owner, symbol.replace("0222", "0223"))):
        try:
            queued_reuse_sites(set(code), code, name, nm)
        except AssertionError:
            continue
        raise AssertionError("unverified queued period reader accepted")
    # The long entry branch cannot be repeated. The long exit branch
    # cannot continue into the cycle. A nested two-iteration loop may.
    def node(n): return (n,())
    g = nx.DiGraph()
    g.add_edges_from((node(a),node(b)) for a,b in (
        (0,1),(1,2),(2,3),(3,4),(4,3),(4,5),(5,2),(5,6),(6,7),(0,7)))
    cuts = {(5,2):{"priority":0,"role":"queuePulse","backedgeBudget":2},
            (4,3):{"priority":1,"role":"inner","backedgeBudget":1}}
    charges = {node(k):v for k,v in enumerate((1,100,2,3,4,5,200,1))}
    plan = Plan(g,cuts)
    result = plan.run({node(0):{0:0}},charges,{1:1,6:2},2)
    assert result[node(7)] == {0:2,3:1+100+3*(2+2*(3+4)+5)+200+1}
    zero = plan.run({node(0):{0:0}},charges,{1:1,6:2},0)
    assert zero[node(7)][3] == 1+100+2+2*(3+4)+5+200+1
    gaps=plan.run({node(0):{0:0}},charges,{},2,{node(4),node(6)})
    assert max(max(v.values()) for v in gaps.values())==201
    # Concrete exhausted CP/BRGE contract: after the last completed
    # slot the expensive rejected-slot path is no longer reachable.
    h = nx.DiGraph()
    h.add_edges_from((node(a),node(b)) for a,b in (
        (0,1),(1,2),(2,3),(2,6),(3,4),(3,5),(4,1),(5,6)))
    bounded = {(4,1):{"priority":0,"role":"queuePulse","backedgeBudget":2,
        "from":"0x4","exitTest":"0x2","exitTarget":"0x6","fallthrough":"0x3"}}
    costs = {node(k):v for k,v in enumerate((1,1,1,1,1,100,1))}
    result = Plan(h,bounded).run({node(0):{0:0}},costs,{},2)
    assert result[node(6)][0] == 1+4+1+1+1+100+1
    reset=Plan(h,bounded).run({node(0):{0:0}},costs,{},2,{node(2)})
    assert reset[node(6)][0]==1+1+100+1
    # A two-slot normal completion still reaches the final exit.
    result = Plan(h,bounded).run({node(0):{0:0}},costs,{5:1},2)
    assert result[node(6)][0] == 1+2*4+2+1

    test_nominal_y_site()
    test_nominal_z_reset()


def test_nominal_y_site():
    owner = "long StepExecutor::performMove<(unsigned char)1>(PrintLine*)"
    symbol = "00800798 00000004 b StepExecutor::queuedPrimarySteps"
    for shortcut in (False, True):
        # Both forms execute the Y bit test. Only the secondary path of
        # the second form needs to load the denominator before stepping.
        base = 40 if shortcut else 6
        code = {0: (2, "ldd", "r24, Y+3"), 2: (2, "sbrs", "r24, 5"),
                4: (2, "rjmp", "0x50"), 70: (2, "sbi", "0x11, 6"),
                80: (2, "ldd", "r24, Y+3"), 82: (2, "sbrs", "r24, 6")}
        edges = [(0,2), (2,4), (2,6), (4,80), (70,80), (80,82)]
        for i in range(4):
            addr = base + 4*i
            code[addr] = (4, "lds", f"r{20+i}, 0x{0x798+i:04X} ; <StepExecutor::queuedPrimarySteps>")
            edges.append((addr, addr+4))
        code[base+16] = (2, "rjmp", "0x46")
        edges.append((base+16,70))
        if shortcut:
            code.update({6: (2, "ldd", "r24, Y+2"), 8: (2, "cpi", "r24, 0x01"),
                         10: (2, "breq", "0x0e"), 12: (2, "rjmp", "0x28"), 14: (2, "sei", "")})
            edges.extend([(6,8), (8,10), (10,12), (10,14), (12,40), (14,70)])

        def site(links, instructions, nm=symbol):
            graph = nx.DiGraph(((a, ()), (b, ())) for a, b in links)
            return nominal_y_site(graph, instructions, lambda _: owner, [0], nm)

        assert site(edges, code) == 6
        rejects = [(edges, code, symbol.replace("0798", "0799")),
                   (edges + [(0,70)], code, symbol),
                   (edges + [(80,70)], code, symbol),
                   (edges + [(80,6)], code, symbol),
                   ([e for e in edges if e != (2,4)], code, symbol)]
        if shortcut:
            rejects.append(([e for e in edges if e != (10,14)], code, symbol))
        check_pcs = [0, 2, 4, base, base+4, base+8, base+12, 70, 80, 82]
        if shortcut:
            check_pcs.extend([6, 8, 10, 12, 14])
        for pc in check_pcs:
            rejects.append((edges, {**code, pc: (2, "nop", "")}, symbol))
        for links, instructions, nm in rejects:
            try:
                site(links, instructions, nm)
            except AssertionError:
                continue
            raise AssertionError("invalid queued Y path accepted")


def test_nominal_z_reset():
    edges = [(10, 12), (12, 16)]
    records = {
        8: (2, "nop", ""),
        10: (2, "ldi", "r24, 0x0F ; 15"),
        12: (4, "sts", "0x03A5, r24 ; 0x8003a5 <ZMotion::correctionCadence_>"),
        16: (2, "nop", ""),
    }
    symbol = "008003a5 00000001 D ZMotion::correctionCadence_"

    def witness(edges, instructions, symbols):
        graph = nx.DiGraph(((a, ()), (b, ())) for a, b in edges)
        def queue_owner(pc):
            return "long StepExecutor::performMove<(unsigned char)1>(...)"
        return nominal_z_reset_site(graph, instructions, queue_owner, symbols)

    assert witness(edges, records, symbol) == 12
    for reason, links, code, nm in (
        ("constant", edges, {**records, 10: (2, "ldi", "r24, 0x0E")}, symbol),
        ("register", edges, {**records, 10: (2, "ldi", "r25, 0x0F")}, symbol),
        ("alternate entry", edges + [(8, 12)], records, symbol),
        ("extra writer", edges + [(16, 18)], {**records, 18: records[12]}, symbol),
        ("symbol address", edges, records, symbol.replace("03a5", "03a6")),
    ):
        try:
            witness(links, code, nm)
        except AssertionError:
            continue
        raise AssertionError("invalid queued nominal Z reset accepted: " + reason)


def nominal_y_site(graph, ins, name, annotations, symbols):
    """Mark the whole queued Y body, including a primary-axis shortcut."""
    states = defaultdict(list)
    for node in graph:
        if name(node[0]).startswith("long StepExecutor::performMove<(unsigned char)1>"):
            states[node[0]].append(node)

    def operands(pc):
        return ins[pc][2].split(";")[0].strip()

    def require(pc, op, args=None, targets=None):
        size = 4 if op == "lds" else 2
        assert pc in states and pc in ins and ins[pc][:2] == (size, op), ("Y instruction", pc, op)
        assert args is None or operands(pc) == args, ("Y operands", pc, args)
        if targets is not None:
            for node in states[pc]:
                assert {n[0] for n in graph.successors(node)} == targets, ("Y edges", pc, targets)

    def jump(pc):
        require(pc, "rjmp")
        targets = {n[0] for node in states[pc] for n in graph.successors(node)}
        assert len(targets) == 1 and pc+2 not in targets, ("Y target", pc, targets)
        require(pc, "rjmp", targets=targets)
        return targets.pop()

    # The direction test skips the whole Y body when bit 5 is clear.
    # Require the skip destination to be the following Z test.
    heads = {pc for pc in annotations if pc in states}
    assert len(heads) == 1, ("queued Y test", heads)
    pc = heads.pop()
    body = pc+6
    require(pc, "ldd", "r24, Y+3", {pc+2})
    require(pc+2, "sbrs", "r24, 5", {pc+4, body})
    skip = jump(pc+4)
    require(skip, "ldd", "r24, Y+3", {skip+2})
    require(skip+2, "sbrs", "r24, 6")
    for addr, parent in ((pc+2, pc), (pc+4, pc+2), (body, pc+2)):
        assert {n[0] for node in states[addr] for n in graph.predecessors(node)} == {parent}, ("Y entry", addr)

    # The secondary path must still read all four bytes of the actual
    # denominator. A separate primary path tests primaryAxis == Y first.
    loads = body
    assert body in ins and body in states, ("Y body", body)
    if ins[body][1] == "ldd":
        require(body, "ldd", "r24, Y+2", {body+2})
        require(body+2, "cpi", "r24, 0x01", {body+4})
        require(body+4, "breq", targets={body+6, body+8})
        require(body+8, "sei")
        loads = jump(body+6)
    rows = re.findall(r"^([0-9a-fA-F]+) 00000004 [bBdD] StepExecutor::queuedPrimarySteps$", symbols, re.M)
    assert len(rows) == 1, ("queued Y denominator", rows)
    first = int(rows[0], 16)-0x800000
    assert loads in ins and loads in states, ("Y denominator load", loads)
    assert 0x200 <= first <= 0x21ff-3 and "<StepExecutor::queuedPrimarySteps>" in ins[loads][2]
    for i in range(4):
        require(loads+4*i, "lds", f"r{20+i}, 0x{first+i:04X}", {loads+4*i+4})

    # Pin 60 is PF6 on all four boards. Removing the proposed tag must
    # disconnect every queued Y rise and the denominator load from entry.
    # Traverse the complete Timer1 graph, retaining the call and IRQ state.
    pulses = {p for p in states if ins[p][1] == "sbi" and operands(p) == "0x11, 6"}
    assert len(pulses) == 1, ("queued Y STEP", pulses)
    work = list(states[pulses.pop()]) + list(states[loads])
    seen = set()
    while work:
        node = work.pop()
        if node in seen or node[0] == body:
            continue
        assert graph.in_degree(node), ("untagged queued Y path", node)
        seen.add(node)
        work.extend(graph.predecessors(node))
    return body


def nominal_z_reset_site(graph, ins, name, symbols):
    # stepPath is inlined. The line table can associate its constant/store
    # pair with the caller instead of CmpCadence::reset. Bind the sole
    # reached queue executor write to the one-byte SRAM object in avr-nm.
    rows = re.findall(r"^([0-9a-fA-F]+) ([0-9a-fA-F]+) (\w) ZMotion::correctionCadence_$",
                      symbols, re.M)
    assert len(rows) == 1, ("cadence symbol", rows)
    absolute, size, kind = rows[0]
    address = int(absolute, 16) - 0x800000
    assert int(size, 16) == 1 and kind in "bBdD" and 0x200 <= address <= 0x21ff, rows
    prefix = "long StepExecutor::performMove<(unsigned char)1>"
    reached = {node[0] for node in graph}
    sites = {pc for pc in reached if name(pc).startswith(prefix) and ins[pc][1] == "sts"
             and int(ins[pc][2].split(",", 1)[0], 16) == address}
    assert len(sites) == 1, ("queued cadence write", sites)
    pc = sites.pop()
    store = re.fullmatch(r"0x([0-9a-fA-F]+), (r\d+)\s*;\s*0x([0-9a-fA-F]+) <ZMotion::correctionCadence_>", ins[pc][2])
    assert ins[pc][0] == 4 and store and int(store[3], 16) == int(absolute, 16), ("cadence store", pc)
    before = pc - 2
    assert before in reached and name(before).startswith(prefix) and ins[before][:2] == (2, "ldi"), ("cadence constant", pc)
    load = re.fullmatch(r"(r\d+), 0x0[fF]", ins[before][2].split(";")[0].strip())
    assert load and load[1] == store[2], ("cadence reset value/register", pc)
    for state in graph:
        if state[0] == pc:
            inputs = {(parent[0], parent[1]) for parent in graph.predecessors(state)}
            assert inputs == {(before, state[1])}, ("cadence reset bypass", pc, inputs)
    return pc


def queued_reuse_sites(reached, ins, name, symbols):
    # A cached interval skips armQueuedEnergy. Classify that path as a
    # plan too, or queue_work_class would omit it from the plan envelope.
    # Bind all four bytes to the actual SRAM object and queued owner.
    rows = re.findall(r"^([0-9a-fA-F]+) 00000004 [bBdD] StepExecutor::stepIntervalTicks$", symbols, re.M)
    assert len(rows) == 1, ("queued period symbol", rows)
    first = int(rows[0], 16) - 0x800000
    assert 0x200 <= first <= 0x21ff - 3
    sites = {}
    for pc in reached:
        size, op, arg = ins[pc]
        if op != "lds":
            continue
        address = int(arg.split(";")[0].split(",")[1], 16)
        if first <= address < first + 4:
            assert size == 4 and name(pc).startswith("long StepExecutor::performMove<(unsigned char)1>")
            assert address not in sites, ("duplicate period read", pc)
            sites[address] = pc
    assert len(sites) == 4, ("queued period reads", sites)
    return list(sites.values())


def landmarks(graph, ins, labels, name, dump, symbols, unified_energy=False):
    reached = {x[0] for x in graph}
    tags = {}
    sites = {}
    def add(key, addresses):
        addresses = set(addresses)
        assert addresses and addresses <= reached,(key,addresses-reached)
        sites[key] = sorted(addresses)
    def entries(prefix):
        return [pc for label,pc in labels.items() if label.startswith(prefix)
                and pc in reached]
    add("queueExecutor",entries("long StepExecutor::performMove<(unsigned char)1>"))
    add("directExecutor",entries("long StepExecutor::performMove<(unsigned char)0>"))
    add("directEnergyPlan",entries("StepExecutor::armDirectStep("))
    add("queueEnergyPlan", entries("StepExecutor::armQueuedEnergy(") +
        queued_reuse_sites(reached, ins, name, symbols))
    add("queueEnergyStart",entries("StepExecutor::startQueuedEnergy("))
    # Separate physical executor work from actual profile recomputation.
    # In particular the interior period read in the queued executor
    # does not visit queuedNextBoundary. Cold initialization and segment
    # retirement can occur in the same vector as a completed slot, so
    # retain all observed combinations rather than assuming exclusivity.
    for key,prefix in (
        ("queueInitialize","StepExecutor::initializeQueuedEnergy("),
        ("queueFinish","StepExecutor::finishQueuedSegment("),
        ("queueRecompute","StepExecutor::queuedNextBoundary("),
        ("queueRestPeriod","StepExecutor::queuedRestPeriod("),
        ("queuePeriod","queuedEnergyPeriod(")):
        pcs=entries(prefix)
        assert len(pcs)==1,(key,pcs)
        if key == "queueRecompute":
            # A simple rise and an attained braking limit now bypass the
            # general boundary calculation. Both still compute a period.
            # Count only the queued caller of the shared quotient helper.
            # A failed general boundary remains charged even before division.
            for callee in ("queuedEnergyPeriod(", "StepExecutor::queuedRestPeriod("):
                calls = [pc for pc in reached if name(pc).startswith("StepExecutor::armQueuedEnergy(")
                         and ins[pc][1] in ("call", "rcall") and "<"+callee in ins[pc][2]]
                assert len(calls) == 1, (key, callee, calls)
                pcs.extend(calls)
        add(key,pcs)
    # Exact linked call sites distinguish slow scale recomputation and
    # the nontrivial root from a reused/unchanged energy boundary.
    for key,callee in (("queueScaleDivide","__udivmodsi4"),
                       ("queueRoot","HAL::integerSqrt(long)")):
        calls={pc for pc in reached if name(pc).startswith("StepExecutor::armQueuedEnergy(")
               and ins[pc][1] in ("call","rcall")
               and "<"+callee+">" in ins[pc][2]}
        assert len(calls)==1,(key,calls)
        add(key,calls)
    add("directionUpdate",entries("StepExecutor::adjustDirections("))
    add("motorWake",entries("StepExecutor::enableSteppers("))
    add("correctionService",entries("StepExecutor::stepSlowedZCompensation("))
    add("correctionDeadline",entries("StepExecutor::correctionDeadline("))
    add("advanceLead",entries("ExtrusionOutput::setLeadSteps("))
    # The reviewed Z owner reaches these helpers only for nonzero
    # pending correction. Keep them as descriptive linked work tags;
    # the unconstrained graph and full-vector costs do not change.
    cmp=entries("ZMotion::correctionLimited(")
    cadence=entries("CmpCadence::level(")
    assert len(cmp)==len(cadence)==1,(cmp,cadence)
    add("cmpPendingWork",cmp+cadence)

    # Instruction addresses are taken from the archived source annotations
    # but must also match the actual reached linked function/call. The
    # classification is descriptive: no data branch is pruned using it.
    def annotated(pattern):
        return [int(m[1],16) for m in re.finditer(
            pattern+r"\s*\n\s*([0-9a-f]+):[^\n]*",dump)]
    add("queueNominalZ",[nominal_z_reset_site(graph,ins,name,symbols)])
    y_tests = annotated(r"if \(move->isYMove\(\)\) \{")
    add("queueNominalY", [nominal_y_site(graph, ins, name, y_tests, symbols)])
    if unified_energy:
        # The elapsed-time ramp is not a classification of the new code.
        # Prove absence in the actual context-sensitive graph; direct
        # energy work is already tagged at its reached armDirectStep entry.
        # No branch is pruned and no charge is removed.
        assert not entries("StepExecutor::nextStepSpeed(")
        assert not entries("RampArithmetic::gain(")
        assert not any(name(pc).startswith(('StepExecutor::nextStepSpeed(',
            'RampArithmetic::gain(')) for pc in reached)
    else:
        # Only guarded direct moves retain the old elapsed-time ramp.
        # Require its actual reached direct context and a real linked gain call.
        ramp=entries("StepExecutor::nextStepSpeed(")
        assert len(ramp)==1,ramp
        add("rampClock",ramp)
        callers={name(x[1][-1]) for x in graph if x[0]==ramp[0] and x[1]}
        assert callers and all("performMove<(unsigned char)0>" in caller for caller in callers),callers
        gain=entries("RampArithmetic::gain(")
        assert len(gain)==1,gain
        add("rampGain",gain)
        gaincalls={pc for pc in reached if name(pc).startswith("StepExecutor::nextStepSpeed(")
                   and ins[pc][1] in ("call","rcall") and "RampArithmetic::gain(" in ins[pc][2]}
        assert len(gaincalls)==1,gaincalls
        # The two tags describe the actual post-gain phase-specific loads.
        # Keep entry/exit connectivity and every data branch; do not treat
        # these tags as proof that any combination is semantically feasible.
        # LTO may specialize the sole guarded direct caller to its static
        # PrintLine/StepClock objects. In that case require the exact absolute
        # symbol and consecutive byte operands, not an arbitrary LDS/STS.
        def absolute(pc, op, symbol, offset):
            if pc not in ins or ins[pc][1]!=op:return False
            arg=ins[pc][2]
            suffix="" if not offset else "+0x%x"%offset
            m=re.fullmatch(r"r\d+, 0x([0-9a-fA-F]+)\s*;\s*0x([0-9a-fA-F]+) <"+re.escape(symbol+suffix)+r">",arg) if op=="lds" else re.fullmatch(r"0x([0-9a-fA-F]+), r1\s*;\s*0x([0-9a-fA-F]+) <"+re.escape(symbol+suffix)+r">",arg)
            return bool(m and int(m[2],16)==0x800000+int(m[1],16))
        # Only the documented shared profile and its guarded-ramp successor
        # have these member displacements. Require the actual object size.
        sizes=re.findall(r"^[0-9a-fA-F]+ ([0-9a-fA-F]+) [bB] PrintLine::direct$",symbols,re.M)
        assert len(sizes)==1 and int(sizes[0],16) in (69,85,93),sizes
        slot_size=int(sizes[0],16)
        for key,pattern,offset,absolute_offset in (
            ("acceleration",r"clock\.peak = RampArithmetic::accelerate\(stepProfile\.vStart, stepProfile\.vMax, increment\);",12,80),
            ("braking",r"return RampArithmetic::decelerate\(clock\.peak, stepProfile\.vEnd, increment\);",16,84)):
            # The time-domain profile dropped 8 bytes at 85; the 69-byte layout
            # also moved the whole profile 16 bytes earlier within the slot.
            if slot_size <= 85: offset-=8
            absolute_offset-=93-slot_size
            found={pc for pc in annotated(pattern) if pc in reached and
                   name(pc).startswith("StepExecutor::nextStepSpeed(") and
                   ((ins[pc][1]=="ldd" and
                     re.fullmatch(r"r\d+, Z\+"+str(offset),ins[pc][2].split(";")[0].strip()))
                    or (absolute(pc,"lds","PrintLine::direct",absolute_offset)
                        and absolute(pc+4,"lds","PrintLine::direct",absolute_offset+1)))}
            assert len(found)==1,(key,found)
            add(key,found)
        first_brake={pc for pc in annotated(r"clock\.ticks = 0;") if pc in reached and
                     name(pc).startswith("StepExecutor::nextStepSpeed(") and
                     ((ins[pc][1]=="st" and ins[pc][2].split(";")[0].strip()=="Z, r1")
                      or all(absolute(pc+4*i,"sts","StepExecutor::stepClocks",i) for i in range(4)))}
        assert len(first_brake)==1,first_brake
        add("brakingStart",first_brake)

    for i,(key,pcs) in enumerate(sites.items()):
        for pc in pcs:
            tags[pc] = tags.get(pc,0) | (1 << i)
    return tags,sites


def analyze(graph, ins, labels, name, dump, cuts, cost, coarse, admission_blocked, symbols, unified_energy=False):
    self_test()
    roots = [x for x in graph if graph.in_degree(x)==0]
    assert len(roots)==1 and roots[0][0]==labels["__vector_17"]
    root = roots[0]
    terminals = [x for x in graph if graph.out_degree(x)==0]
    assert terminals and all(ins[x[0]][1]=="reti" for x in terminals)
    tags,sites = landmarks(graph,ins,labels,name,dump,symbols,unified_energy)
    charges = {x:cost(ins[x[0]][1]) for x in graph}
    assert set(admission_blocked)<=set(graph) and root in admission_blocked
    blocked_charges={x:charges[x] if x in admission_blocked else 0 for x in graph}
    plan = Plan(graph,cuts)
    out = {}
    for group in sorted(map(int,coarse)):
        result = plan.run({root:{0:0}},charges,tags,group)
        # Reuse the same connected CFG/loop witness and work masks,
        # but charge only instructions whose boundaries block nested
        # admission. This is total own blocked execution per vector,
        # NOT a longest blackout or compare response in wall time.
        blocked_result=plan.run({root:{0:0}},blocked_charges,tags,group)
        ends = {};blocked_ends={}
        for x in terminals:
            if x in result:
                merge(ends,result[x])
            if x in blocked_result:
                merge(blocked_ends,blocked_result[x])
        assert ends.keys()==blocked_ends.keys()
        assert all(0<blocked_ends[k]<=v for k,v in ends.items())
        assert ends and max(ends.values()) <= coarse[str(group)]
        classes = []
        for mask,cycles in sorted(ends.items()):
            events = [key for i,key in enumerate(sites) if mask & (1<<i)]
            classes.append({"visitedLinkedWork":events,"bodyUpperCycles":cycles,
                            "admissionBlockedBodyUpperCycles":blocked_ends[mask]})
        # Do not charge unblocked arithmetic between opportunities to
        # one blackout. Reuse the same bounded connected plan, without
        # work tags. Include the instruction starting at the previous
        # eligible boundary, all following blocked instructions, and
        # the initial prefix from vector entry. Ignore actual nested
        # selection and return delay: they remain composition terms.
        eligible=set(graph)-set(admission_blocked)
        gaps=plan.run({root:{0:0}},charges,{},group,eligible)
        gap_state,gap=max(((x,v[0]) for x,v in gaps.items()),key=lambda row:row[1])
        assert 0<gap<=max(blocked_ends.values())+max(charges.values())
        out[str(group)]={"intrinsicAdmissionGapOwnUpperCycles":gap,
                         "intrinsicAdmissionGapLastInstructionPc":hex(gap_state[0]),
                         "bodyUpperCycles":max(ends.values()),
                         "admissionBlockedBodyUpperCycles":max(blocked_ends.values()),
                         "classes":classes}
    return {"closedConditionalPaths":True,
            "landmarks":{k:[hex(pc) for pc in pcs] for k,pcs in sites.items()},
            "byAssumedMaxGroup":out,"releaseProof":False,
            "premises":["reviewed feedback budgets and valid object state",
                        "unconstrained ordinary data branches retained; linked-work tags not proof of semantic feasibility",
                        "own CPU only; no nested IRQ, arrival or foreground capacity certificate",
                        "admission-blocked charge includes I=0 and SEI/SREG enabling delay states; caller adds vector entry, in-flight instructions and resumed instructions after nested RETI",
                        "blocked own work excludes unblocked math and all other IRQs; not a wall-wait bound without complete arrivals and priority/foreground proof",
                        "intrinsic gap resets at each abstract eligible boundary, includes its following instruction, excludes hardware entry/nested IRQ and resumed admission delay; no guarantee that a given pending vector wins"]}
