"""Instruction-level foreground IRQ-mask diagnostic on the linked images.

Reuse the verified stack walk's exact instruction graph, including compiler
switch-table entries, tail transfers and return-address/stack adjustments.
Discover reachable (function, entry I) contexts by a monotone return-summary
fixed point. Track saved SREG.I through registers and direct Y-frame spills.

This is conditional on valid AVR ABI and stack/device object ownership.
Unknown restores are explored both ways and retained as blockers. Ordinary
data branches are unconstrained. This deliberately does not claim a composed
IRQ response bound or discard non-returning paths.
"""
import bisect
import collections
import hashlib
import re
import networkx as nx
from terminal_reset_proof import classify_graph, verify as verify_terminal_reset
from foreground_open_budget import cumulative, self_test as cumulative_self_test



def io_address(token):
    try:
        return int(token, 0)
    except ValueError:
        return None


def step_bits(base, ins, I, regs, slots, writes, no_write):
    """Update just SREG.I provenance; return all possible next I values."""
    pc, depth, y, _ = base
    _, op, arg = ins[pc]
    a = arg.split(";")[0].strip()
    t = a.split(", ")
    regs, slots = dict(regs), dict(slots)

    def put(reg, val):
        if not re.fullmatch(r"r\d+", reg):
            raise ValueError((hex(pc), op, a, "invalid register"))
        n = int(reg[1:])
        if val is None:
            regs.pop(n, None)
        else:
            regs[n] = val

    def get(reg):
        return regs.get(int(reg[1:]))

    def slot(operand):
        m = re.fullmatch(r"Y(?:\+(\d+|0x[0-9a-fA-F]+))?", operand)
        return (-y - int(m[1] or "0", 0)) if m and y is not None else None

    # Only track constant values for the explicit I bit; arbitrary arithmetic
    # discards provenance. A direct compiler frame access cannot alias the
    # return address under the same valid-object premise as the stack walk.
    # Direct SREG LDS/STS uses the data-space address, not the IO address.
    unknown_restore = False
    enabling_write = False
    next_i = (I,)
    if (op == "in" and io_address(t[1]) == 0x3f) or (op == "lds" and io_address(t[1]) == 0x5f):
        put(t[0], I)
    elif ((op == "out" and io_address(t[0]) == 0x3f) or
          (op == "sts" and io_address(t[0]) == 0x5f)):
        bit = get(t[1])
        unknown_restore = bit is None
        next_i = (0, 1) if bit is None else (bit,)
        enabling_write = True
    elif op == "sei" or (op == "bset" and a == "7"):
        next_i = (1,)
        enabling_write = True
    elif op == "cli" or (op == "bclr" and a == "7"):
        next_i = (0,)
    elif op == "push":
        value = get(t[0])
        if value is not None:
            slots[depth] = value
        else:
            slots.pop(depth, None)
    elif op == "pop":
        put(t[0], slots.pop(depth-1, None))
    elif op == "mov":
        put(t[0], get(t[1]))
    elif op == "movw":
        dest, src = (int(x[1:]) for x in t)
        lo, hi = regs.get(src), regs.get(src+1)
        put("r"+str(dest), lo)
        put("r"+str(dest+1), hi)
    elif op in ("ldi", "ser"):
        put(t[0], 1 if op == "ser" else int(t[1],0) >> 7)
    elif op == "clr" or (op == "eor" and t[0] == t[1]):
        put(t[0], 0)
    elif op in ("andi", "ori"):
        bit = (int(t[1],0) >> 7) & 1
        put(t[0], (bit if (op == "andi" and not bit) or (op == "ori" and bit)
                   else get(t[0])))
    elif op in ("ld", "ldd"):
        key = slot(t[1])
        put(t[0], slots.get(key) if key is not None else None)
    elif op in ("st", "std"):
        key = slot(t[0])
        if key is not None:
            if get(t[1]) is None:
                slots.pop(key, None)
            else:
                slots[key] = get(t[1])
    elif op in ("adiw", "sbiw"):
        put(t[0], None)
        put("r"+str(int(t[0][1:])+1), None)
    elif op in ("mul", "muls", "mulsu", "fmul", "fmuls", "fmulsu"):
        put("r0", None)
        put("r1", None)
    elif op in ("lpm", "elpm"):
        put(t[0] if a else "r0", None)
    elif op in writes:
        put(t[0], None)
    elif op not in no_write and not op.startswith("br"):
        raise ValueError((hex(pc), op, a, "unknown register effects"))
    if op in ("ld", "st", "lpm", "elpm"):
        for i, pointer in enumerate(("X","Y","Z")):
            if re.search(r"(?:^|, )(?:"+pointer+r"\+|-"+pointer+r")(?:,|$)", a):
                regs.pop(26+2*i, None)
                regs.pop(27+2*i, None)
    return next_i, enabling_write, unknown_restore, regs, slots


def discover(ins, trace, main, writes, no_write, state_limit=300000):
    """Discover actual call contexts, not every function under I=0."""
    returns = collections.defaultdict(set)
    dependents = collections.defaultdict(set)
    contexts = {}
    pending = {(main,0)}
    while pending:
        ctx = pending.pop()
        root, entry_i = ctx
        cfg = trace[root]
        start = (cfg["entry"], entry_i, False)
        todo, queued = collections.deque([start]), {start}
        facts = {start: ({1:0}, {})}
        graph = nx.DiGraph()
        calls, unknown = {}, set()
        exits = set()

        def propagate(state, successor, regs, slots):
            graph.add_edge(state, successor)
            old = facts.get(successor)
            if old is not None:
                # Meet equal known bits; disagreement is unknown. Keeping
                # only one fact map per stack/I/delay state prevents an
                # exponential product of unrelated LDI register values.
                regs={r:b for r,b in old[0].items() if regs.get(r)==b}
                slots={k:b for k,b in old[1].items() if slots.get(k)==b}
                if old==(regs,slots):
                    return
            facts[successor]=(regs,slots)
            if successor not in queued:
                todo.append(successor)
                queued.add(successor)

        while todo:
            state = todo.popleft()
            queued.remove(state)
            if len(facts) > state_limit:
                raise ValueError((hex(root),entry_i,"foreground I-state limit"))
            graph.add_node(state)
            base,I,delayed=state
            pc=base[0]
            _,op,_=ins[pc]
            ni,enable,unresolved,regs,slots=step_bits(base,ins,I,*facts[state],writes,no_write)
            if unresolved:
                unknown.add(pc)
            if op=="ret":
                exits.add(I)
            if base in cfg["calls"]:
                callee=(cfg["calls"][base],I)
                calls[state]=callee
                if callee not in contexts and callee!=ctx:
                    pending.add(callee)
                dependents[callee].add(ctx)
                ni=tuple(returns[callee])
                # Ordinary AVR ABI: the caller's saved register spills and
                # r2-r17/r28-r29 survive a returning call; r1 is zero again.
                # Any value passed via argument registers is unknown in the
                # callee, so an argument-based SREG restore is not silently
                # assumed safe. ABI/assembly ownership remains a premise.
                regs={r:b for r,b in regs.items() if 2<=r<=17 or r in (28,29)}
                regs[1]=0
                enable=False
            for successor in cfg["edges"][base]:
                next_slots={k:b for k,b in slots.items() if 3<=k<successor[1]}
                for i in ni:
                    ns=(successor,i,bool(enable and i))
                    propagate(state,ns,regs,next_slots)
        contexts[ctx]={"graph":graph,"calls":calls,"unknown":unknown,"entry":start,"returns":exits}
        # Least fixed point over possible returning I states. All edges
        # through a call are enabled only by a witnessed abstract return.
        if not exits <= returns[ctx]:
            returns[ctx].update(exits)
            pending.update(dependents[ctx])
    return contexts


def blocked(state):
    return not state[1] or state[2]


def heater_snapshot_context(labels, closed):
    # LTO may promote this same helper to a private symbol. Accept only the
    # witnessed numeric lto_priv suffix, not arbitrary clones or name prefixes.
    pattern=(r"\(anonymous namespace\)::heaterClockSnapshot\(unsigned int&\)"
             r"(?: \[clone \.lto_priv\.[0-9]+\])?")
    matches=[k for k in closed if re.fullmatch(pattern,labels.get(k[0],""))]
    assert len(matches)==1 and matches[0][1]==0, ("unique closed heater snapshot",matches)
    return matches[0]


def snapshot_wrap_cover(ins, labels, contexts, closed, cost, hal):
    """Refine only the fully masked Timer3 snapshot, not global P0.

    Sticky TOV3 initially arbitrary, plus at most one new wrap in a
    path shorter than a full 16-bit timer period even at /1. All
    compare-flag/data branches remain unrestricted. Reuse the closed
    synchronization callee's full cost. The single W1C dominates
    its returns; an unused wrap can occur on either side of W1C.
    """
    start=hal.index("void synchronizeHeaterSamples()")
    end=hal.index("bool heaterAgeLive",start)
    digest=hashlib.sha256(hal[start:end].encode()).hexdigest()
    assert digest=="b52e502385bd078633a270fb62397a404c5ca4587df3106f516372cdb6271683"
    snapshot=heater_snapshot_context(labels,closed)
    info=contexts[snapshot]
    sync,=set(info["calls"].values())
    assert len(info["calls"])==3 and sync in closed
    assert labels[sync[0]].startswith("(anonymous namespace)::synchronizeHeaterSamples()")
    child=contexts[sync]
    assert not child["calls"]
    assert 0<closed[snapshot]<65536
    def args(pc):
        return tuple(v.strip().lower() for v in ins[pc][2].split(";")[0].split(","))
    def pc(state):
        return state[0][0]
    def flag_test(p):
        return ins[p][1] in ("sbic","sbis") and args(p)==("0x18","0")
    def writes_clock_or_flags(p):
        op=ins[p][1]
        a=args(p)
        if op in ("out","sbi","cbi"):
            # TIFR3, or data-addressed Timer3 clock/counter registers.
            return int(a[0],0)==0x18
        if op=="sts":
            return int(a[0],0) in (0x38,0x90,0x91,0x92,0x94,0x95)
        return False
    parent_pcs={pc(x) for x in info["graph"]}
    child_pcs={pc(x) for x in child["graph"]}
    assert len([p for p in parent_pcs if flag_test(p)])==5
    assert not any(flag_test(p) for p in child_pcs)
    assert not any(writes_clock_or_flags(p) for p in parent_pcs)
    clear,=[p for p in child_pcs if writes_clock_or_flags(p)]
    assert ins[clear][1]=="out" and args(clear)==("0x18","r24")
    assert ins[clear-2][1]=="ldi" and args(clear-2)==("r24","0x01")
    g=child["graph"]
    for state in g:
        if pc(state)==clear:
            assert {pc(x) for x in g.predecessors(state)}=={clear-2}
    without_clear=g.subgraph(x for x in g if pc(x)!=clear)
    assert child["entry"] in without_clear
    assert not any(ins[pc(x)][1]=="ret" for x in nx.descendants(without_clear,child["entry"]))
    assert all(x[1]==0 for x in g)
    assert all(x[1]==0 for x in info["graph"])

    # State is (sticky flag, whether the one possible new wrap was
    # consumed). In-flight wrap during any skip is covered by allowing
    # the wrap before its flag sample. Other flag bits stay abstract.
    graph=info["graph"]
    dp={info["entry"]:{(0,0):0,(1,0):0}}
    exits=[]
    for state in nx.topological_sort(graph):
        p=pc(state);op=ins[p][1]
        pending=dp.pop(state,{})
        for (flag,used),n in list(pending.items()):
            if not used:
                pending[1,1]=max(pending.get((1,1),0),n)
        for (flag,used),n in pending.items():
            n+=cost(op)
            children=list(graph.successors(state))
            if flag_test(p):
                after=p+ins[p][0]
                skipped=after+ins[after][0]
                assert {pc(x) for x in children}=={after,skipped}
                skip=(flag==int(op=="sbis"))
                children=[x for x in children if pc(x)==(skipped if skip else after)]
            out=((flag,used),)
            if state in info["calls"]:
                assert info["calls"][state]==sync
                n+=closed[sync]
                out=((0,1),) if used else ((0,0),(0,1),(1,1))
            if not children:
                assert op=="ret"
                exits.append(n)
            for x in children:
                d=dp.setdefault(x,{})
                for k in out:d[k]=max(d.get(k,0),n)
    assert exits
    upper=max(exits)
    assert 0<upper<=closed[snapshot]
    return snapshot,upper,dict(sourceSpanSha256=digest,unrestrictedSnapshotCycles=closed[snapshot],
        wrapCorrelatedSnapshotCycles=upper,clearPc=hex(clear),
        initialStickyArbitrary=True,maxNewWraps=1,releaseProof=False)


def analyze(ins, labels, contexts, cost, terminal=None, heater_source=None, eeprom_sites=None):
    addresses=sorted(labels)
    def name(pc):
        a=addresses[bisect.bisect_right(addresses,pc)-1]
        return labels[a]+"+"+hex(pc-a)
    def context_name(ctx):
        return {"function":name(ctx[0]),"entryI":ctx[1]}

    # Only for the heater-response proof: classify the exact terminal
    # endpoints after verifying linked shutdown and dominance in each
    # reachable context. The unbounded CPU wait itself is not made finite.
    terminal_contexts = []
    if terminal is not None:
        contexts = {k:dict(v) for k,v in contexts.items()}
        for k,v in contexts.items():
            g,sites=classify_graph(v["graph"],v["calls"],v["entry"],terminal)
            if sites:
                terminal_contexts.append({**context_name(k),"sites":sorted(set(sites))})
                v["graph"]=g
        assert terminal_contexts, "no verified terminal reset endpoints reached"

    # First close full, never-opening masked callees in bottom-up order.
    # Recursion and any local CFG loop remain unresolved, not assigned a
    # guessed cost. Later iterations may resolve only proven child DAGs.
    closed={}
    candidates={k for k,v in contexts.items()
                if k[1]==0 and all(s[1]==0 for s in v["graph"]) and
                not v["unknown"] and nx.is_directed_acyclic_graph(v["graph"])}
    def longest(g, calls, callee_bounds=None, stalls=()):
        if callee_bounds is None:callee_bounds=closed
        depth={}
        for s in nx.topological_sort(g):
            child = callee_bounds[calls[s]] if s in calls and calls[s][1]==0 else 0
            pc=s[0][0]
            own=cost(ins[pc][1]) + (4 if pc in stalls else 0)
            depth[s]=own+child+max((depth[p] for p in g.predecessors(s)),default=0)
        return max(depth.values(),default=0)
    while candidates:
        ready=[k for k in candidates if all(c in closed for c in contexts[k]["calls"].values())]
        if not ready:
            break
        for k in ready:
            v=contexts[k]
            closed[k]=longest(v["graph"],v["calls"])
            candidates.remove(k)

    rows=[]
    for k,v in sorted(contexts.items()):
        g=v["graph"]
        mask=g.subgraph(s for s in g if blocked(s))
        cycles=[]
        for component in nx.strongly_connected_components(mask):
            if len(component)>1 or any(mask.has_edge(s,s) for s in component):
                pcs=sorted({s[0][0] for s in component})
                cycles.append({"states":len(component),"first":name(pcs[0]),"last":name(pcs[-1])})
        unknown_calls=sorted({(s[0][0],c) for s,c in v["calls"].items()
                              if s[1]==0 and c not in closed})
        masked_calls=sorted({(s[0][0],c) for s,c in v["calls"].items() if s[1]==0})
        bound=None if cycles or unknown_calls or v["unknown"] else longest(mask,v["calls"])
        if mask or v["unknown"] or any(i!=k[1] for i in v["returns"]):
            rows.append({**context_name(k),"states":len(g),"maskedStates":len(mask),
                         "returnI":sorted(v["returns"]),
                         "unknownRestores":[name(pc) for pc in sorted(v["unknown"])],
                         "maskedLocalCycles":cycles,
                         "maskedCalls":[{"site":name(pc),**context_name(c)} for pc,c in masked_calls],
                         "unclosedMaskedCalls":[{"site":name(pc),**context_name(c)} for pc,c in unknown_calls],
                         "localPlusClosedCalleeCycles":bound,
                         "fullyMaskedAcyclicCalleeCycles":closed.get(k)})
    unresolved=[r for r in rows if r["localPlusClosedCalleeCycles"] is None]
    changed=[r for r in rows if any(i!=r["entryI"] for i in r["returnI"])]
    # Interprocedural continuity: a call entered with I=0 must be
    # wholly masked and charged in its caller. For I=1 the boundary
    # after CALL is an admission opportunity, even when CALL was the
    # mandatory instruction after SEI/SREG restore. A RET with I=1
    # likewise ends any enabling delay. Changed return I, unknown
    # restores or a masked call not fully closed invalidate this bound.
    unknown_count=sum(len(v["unknown"]) for v in contexts.values())
    masked_callees={c for v in contexts.values() for s,c in v["calls"].items() if s[1]==0}
    max_instruction=max(cost(ins[s[0][0]][1]) for v in contexts.values() for s in v["graph"])
    local_max=max((r["localPlusClosedCalleeCycles"] or 0 for r in rows),default=0)
    continuous=None
    if terminal is not None and not unresolved and not changed and not unknown_count and masked_callees<=closed.keys():
        # Include the in-flight instruction immediately preceding the
        # first blocked boundary (e.g. CLI or a saved-SREG write).
        continuous=local_max+max_instruction
    refinement=None
    if heater_source is not None and continuous is not None:
        snapshot,upper,refinement=snapshot_wrap_cover(ins,labels,contexts,closed,cost,heater_source)
        refined={}
        # Original closure insertion order is child before parent.
        for k in closed:
            v=contexts[k]
            refined[k]=upper if k==snapshot else longest(v["graph"],v["calls"],refined)
            assert refined[k]<=closed[k]
        local=[]
        for k,v in contexts.items():
            mask=v["graph"].subgraph(x for x in v["graph"] if blocked(x))
            if not mask:continue
            local.append(refined[k] if k in refined else longest(mask,v["calls"],refined))
        value=max(local)+max_instruction
        assert value<=continuous
        refinement.update(unrestrictedContinuousForegroundCycles=continuous,
            conditionalContinuousForegroundCycles=value,
            premises="same valid object and nonterminal running Timer3 scope; original P0 fields unchanged")
    cumulative_budget = None
    if continuous is not None:
        cumulative_budget = cumulative(ins, contexts, cost, closed)
        assert cumulative_budget["maxForegroundClocksByOpenInstructionCount"][0] == local_max
    extra={}
    if eeprom_sites is not None:
        # Price every visit, including transitive calls. Keep the nominal
        # graph and its 64 open-instruction bins unchanged for other users.
        assert not unresolved and not changed and masked_callees<=closed.keys() and eeprom_sites
        reached={s[0][0] for v in contexts.values() for s in v["graph"]}
        assert eeprom_sites <= reached
        charged={}
        for k in closed:  # child before parent
            v=contexts[k]
            charged[k]=longest(v["graph"],v["calls"],charged,eeprom_sites)
            assert charged[k]>=closed[k]
        peak=max(longest(v["graph"].subgraph(s for s in v["graph"] if blocked(s)),
                         v["calls"],charged,eeprom_sites) for v in contexts.values())
        flight=max(cost(ins[p][1])+(4 if p in eeprom_sites else 0) for p in reached)
        assert peak>=local_max and flight>=max_instruction
        extra["eepromAdmission"]=dict(sites=sorted(map(hex,eeprom_sites)),extraPerVisit=4,
            largestClosedLocalCycles=peak,maxInFlightInstructionCycles=flight,
            continuousForegroundHeaterResponseCycles=peak+flight)
    return {**extra,"contexts":len(contexts),"states":sum(len(v["graph"]) for v in contexts.values()),
            "cumulativeForeground":cumulative_budget,
            "conditionalTimer3SnapshotRefinement":refinement,
            "closedMaskedCallees":len(closed),"maskedContexts":len(rows),
            "unresolvedContexts":len(unresolved),"changedReturnIContexts":len(changed),
            "largestClosedLocalCycles":local_max,
            "terminalHeaterOffContexts":terminal_contexts,
            "terminalHeaterOffProof":terminal,
            "maskedCalleesAllClosed":masked_callees<=closed.keys(),
            "maxInFlightInstructionCycles":max_instruction,
            "continuousForegroundHeaterResponseCycles":continuous,
            "rows":rows,"releaseProof":False,
            "limitations":["valid AVR ABI, compiler spill and device/SRAM ownership assumed",
                           "ordinary data branches overapproximated; loops not bounded by guess",
                           "terminal wait remains unbounded in CPU time; only its proven heater-off suffix is truncated",
                           "continuous foreground bound requires all masked callees closed and unchanged return I",
                           "interrupt nesting, priority and RETI restart not yet composed"]}


def inventory(z,board,fg,irq,*,price_eeprom=False):
    trace={}
    frame=fg.inventory(z,board,True,trace)
    assert not frame["errors"],frame["errors"]
    ins,_,labels=fg.decode_linked(z.read(board+"/disassembly.txt").decode(),board)
    contexts=discover(ins,trace,int(frame["main"],16),irq["WRITES"],irq["NO_WRITE"])
    terminal=verify_terminal_reset(board,ins,labels,z.read(board+"/symbols.txt").decode(),fg.target,irq["cost"])
    sites={int(pc,16) for pc,reg,op in frame["explicitSystemRegisterSites"]
           if reg=="EECR" and op in ("out","sbi","cbi","sts")}
    result=analyze(ins,labels,contexts,irq["cost"],terminal,
        z.read(board+"/build/sketch/HAL.cpp").decode(),sites if price_eeprom else None)
    result["explicitSystemRegisterSites"]=frame["explicitSystemRegisterSites"]
    return result


def self_test(irq):
    cumulative_self_test()
    from terminal_reset_proof import self_test as terminal_test
    terminal_test()
    from pathlib import Path
    import runpy
    progress_lookup=runpy.run_path(str(Path(__file__).with_name("progress-grant-bound.py")))["helper_address"]
    snapshot_name="(anonymous namespace)::heaterClockSnapshot(unsigned int&)"
    for name in (snapshot_name,"(anonymous namespace)::watchdogProgressLive()",
                 "(anonymous namespace)::checkHeaterLeases()"):
        for suffix in ("", " [clone .lto_priv.624]", " [clone .lto_priv.635]"):
            assert progress_lookup({0x100:name+suffix},name)==0x100
        invalid=[{}, {0x100:name,0x200:name+" [clone .lto_priv.624]"}]
        invalid.extend({0x100:name+suffix} for suffix in
            (" [clone .constprop.0]", " [clone .isra.0]", " [clone .lto_priv.x]",
             " [clone .lto_priv.624] extra", "unexpected"))
        for labels in invalid:
            try:
                progress_lookup(labels,name)
            except AssertionError:
                pass
            else:
                raise AssertionError(("unreviewed or ambiguous progress helper accepted",name,labels))
    for suffix in ("", " [clone .lto_priv.626]", " [clone .lto_priv.635]"):
        assert heater_snapshot_context({0x100:snapshot_name+suffix},{(0x100,0):100})==(0x100,0)
    rejected=[
        ({0x100:snapshot_name},{}),  # A label alone is not a closed context.
        ({0x100:snapshot_name},{(0x100,1):100}),
        ({0x100:snapshot_name,0x200:snapshot_name+" [clone .lto_priv.626]"},
         {(0x100,0):100,(0x200,0):100}),
    ]
    for suffix in (" [clone .constprop.0]", " [clone .isra.0]", " [clone .lto_priv.x]",
                   " [clone .lto_priv.626] extra", "unexpected"):
        rejected.append(({0x100:snapshot_name+suffix},{(0x100,0):100}))
    for labels,closed in rejected:
        try:
            heater_snapshot_context(labels,closed)
        except AssertionError:
            pass
        else:
            raise AssertionError(("unreviewed or ambiguous heater snapshot accepted",labels,closed))
    # Synthetic linked CFGs use the same local graph contract as the
    # foreground walker. All calls are actual callsite boundaries, not
    # arbitrary function-name reachability.
    def fixture(spec, eeprom_sites=None):
        ins,trace,labels={},{},{}
        for root,steps in spec.items():
            labels[root]="fixture"+hex(root)
            edges,calls={},{}
            states=[(root+2*i,d,y,None) for i,(_,_,d,y,_,_) in enumerate(steps)]
            for state,(op,arg,_,_,next_indices,call) in zip(states,steps):
                ins[state[0]]=(2,op,arg)
                edges[state]={states[i] for i in next_indices}
                if call is not None:
                    calls[state]=call
            trace[root]={"entry":states[0],"edges":edges,"calls":calls}
        contexts=discover(ins,trace,min(spec),irq["WRITES"],irq["NO_WRITE"])
        return contexts,analyze(ins,labels,contexts,irq["cost"],eeprom_sites=eeprom_sites)

    # One physical EEPROM strobe reached twice through the same masked
    # callee costs eight extra clocks, plus one in the in-flight allowance.
    _,r=fixture({
      0x100:[
        ("call","0x200",3,None,[1],0x200),
        ("call","0x200",3,None,[2],0x200),
        ("ret","",3,None,[],None),
      ],
      0x200:[
        ("sbi","0x1f, 0",3,None,[1],None),
        ("ret","",3,None,[],None),
      ]}, {0x200})
    assert r["largestClosedLocalCycles"]==29
    assert r["eepromAdmission"]==dict(sites=["0x200"],extraPerVisit=4,
        largestClosedLocalCycles=37,maxInFlightInstructionCycles=6,
        continuousForegroundHeaterResponseCycles=43)

    # main enables I, saves it, masks, calls a helper that saves the
    # already-masked I through PUSH/POP, restores the outer saved I, then
    # repeats SEI. The helper is included in a continuous blackout.
    ctx,r=fixture({
      0x100:[
        ("sei","",3,None,[1],None),
        ("nop","",3,None,[2],None),
        ("in","r16, 0x3f",3,None,[3],None),
        ("cli","",3,None,[4],None),
        ("call","0x200",3,None,[5],0x200),
        ("out","0x3f, r16",3,None,[6],None),
        ("sei","",3,None,[7],None),
        ("nop","",3,None,[8],None),
        ("ret","",3,None,[],None),
      ],
      0x200:[
        ("in","r18, 0x3f",3,None,[1],None),
        ("push","r18",3,None,[2],None),
        ("cli","",4,None,[3],None),
        ("ldi","r18, 0x80",4,None,[4],None),
        ("pop","r18",4,None,[5],None),
        ("out","0x3f, r18",3,None,[6],None),
        ("ret","",3,None,[],None),
      ]})
    assert ctx[(0x200,0)]["returns"]=={0}
    assert ctx[(0x100,0)]["returns"]=={1}
    assert r["unresolvedContexts"]==0 and r["closedMaskedCallees"]==1
    assert r["largestClosedLocalCycles"]==21, r
    # In the main trace, successive enabling writes both delay admission.
    assert any(st[0][0]==0x100+2*7 and st[1:]==(1,True)
               for st in ctx[(0x100,0)]["graph"])

    # A direct Y-frame spill can restore I even after its register was
    # overwritten. An unknown restore must explore *both* possibilities.
    ctx,r=fixture({0x100:[
        ("sei","",6,-6,[1],None),
        ("in","r18, 0x3f",6,-6,[2],None),
        ("std","Y+1, r18",6,-6,[3],None),
        ("cli","",6,-6,[4],None),
        ("ldi","r18, 0x00",6,-6,[5],None),
        ("ldd","r19, Y+1",6,-6,[6],None),
        ("out","0x3f, r19",6,-6,[7],None),
        ("out","0x3f, r20",6,-6,[8],None),
        ("ret","",6,-6,[],None),
    ]})
    assert ctx[(0x100,0)]["returns"]=={0,1}
    assert ctx[(0x100,0)]["unknown"]=={0x100+2*7}
    assert r["unresolvedContexts"]==1

    # A local polling loop after CLI is never called a finite path.
    _,r=fixture({0x100:[
        ("cli","",3,None,[1],None),
        ("nop","",3,None,[1,2],None),
        ("ret","",3,None,[],None),
    ]})
    assert r["unresolvedContexts"]==1
    assert r["rows"][0]["maskedLocalCycles"]
    import sys
    print("Foreground mask CFG: saved SREG, nested call, frame spill, delayed enable and unresolved loop fixtures PASS", file=sys.stderr)

