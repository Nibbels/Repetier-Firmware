"""Bound Timer5 check -> heater grant and WDI edge on linked success paths.

The general fully-masked snapshot bound includes the third synchronization
which can only return false. Keep that failure path in the general blackout
bound, but reject it here only after proving the linked return-value branch.
No timing assumption about the number of hardware counter wraps is needed.
"""
import networkx as nx


def verify(ins, labels, target, cost, mask):
    names = {name:pc for pc,name in labels.items()}
    ordered = sorted(labels)
    closed = {r["function"]:r["fullyMaskedAcyclicCalleeCycles"] for r in mask["rows"]
              if r["entryI"] == 0 and r["fullyMaskedAcyclicCalleeCycles"] is not None}
    setter = names["HAL::setHeaterDuty(unsigned char, unsigned char, HAL::HeaterSample*)"]
    snapshot = names["(anonymous namespace)::heaterClockSnapshot(unsigned int&)"]
    progress = names["(anonymous namespace)::watchdogProgressLive()"]
    ping, = (pc for pc,name in labels.items() if name.startswith("(anonymous namespace)::pingWatchdog()"))

    def op(pc):
        return ins[pc][1]

    def arg(pc):
        return ins[pc][2].split(";")[0].strip()

    def nxt(pc):
        return pc+ins[pc][0]

    def dest(pc):
        return target(ins[pc][2])

    def graph(root):
        limit = ordered[ordered.index(root)+1]
        g = nx.DiGraph()
        todo = [root]
        seen = set()
        while todo:
            pc = todo.pop()
            if pc in seen:
                continue
            assert root <= pc < limit and pc in ins, (labels[root],hex(pc))
            seen.add(pc)
            g.add_node(pc)
            opcode = op(pc)
            if opcode == "ret":
                children = []
            elif opcode in ("rjmp","jmp"):
                children = [dest(pc)]
            elif opcode.startswith("br"):
                children = [nxt(pc),dest(pc)]
            elif opcode in ("sbrc","sbrs","sbic","sbis","cpse"):
                children = [nxt(pc),nxt(nxt(pc))]
            else:
                assert opcode not in ("icall","eicall","ijmp","eijmp","reti") and not opcode.startswith(".")
                children = [nxt(pc)]
            g.add_edges_from((pc,q) for q in children)
            todo.extend(children)
        assert nx.is_directed_acyclic_graph(g)
        return g

    def segment(g, start, end):
        assert nx.has_path(g,start,end)
        return g.subgraph((nx.descendants(g,start)|{start}) & (nx.ancestors(g,end)|{end}))

    def dominates(g, root, site, end):
        assert nx.has_path(g,root,end) and site in g
        assert root==site or not nx.has_path(nx.subgraph_view(g,filter_node=lambda p:p!=site),root,end)

    def call_site(g, address):
        sites=[pc for pc in g if op(pc) in ("call","rcall") and dest(pc)==address]
        assert len(sites)==1,(hex(address),sites)
        return sites[0]

    def longest(g, start, end, overrides=None):
        d={}
        overrides=overrides or {}
        for pc in nx.topological_sort(segment(g,start,end)):
            opcode=op(pc)
            assert opcode not in ("sei","reti") and not (opcode=="out" and arg(pc).startswith("0x3f,"))
            assert not (opcode=="sts" and arg(pc).lower().startswith("0x005f,"))
            value=cost(opcode)
            if opcode in ("call","rcall"):
                callee=dest(pc)
                full=closed[labels[callee]+"+0x0"]
                value+=overrides.get(callee,full)
            d[pc]=value+max((d[q] for q in g.predecessors(pc) if q in d),default=0)
        return d[end]

    # The progress leaf's range check is exactly unsigned left in 5..12500
    # (subtract 5, compare 12496), and sticky compare-A must be absent.
    pg=graph(progress)
    required=[("lds","r24, 0x0128"),("lds","r25, 0x0129"),
              ("lds","r18, 0x0124"),("lds","r19, 0x0125"),
              ("sbiw","r24, 0x05"),("sub","r24, r18"),("sbc","r25, r19"),
              ("cpi","r24, 0xD0"),("sbci","r25, 0x30")]
    pc=progress
    for opcode,operand in required:
        assert (op(pc),arg(pc))==(opcode,operand),(hex(pc),op(pc),arg(pc))
        pc=nxt(pc)
    assert op(pc)=="brcc"
    bad=dest(pc)
    pc=nxt(pc)
    for opcode,operand in [("in","r24, 0x1a"),("lsr","r24"),("andi","r24, 0x01"),
                           ("ldi","r25, 0x01"),("eor","r24, r25"),("ret","")]:
        assert (op(pc),arg(pc))==(opcode,operand)
        pc=nxt(pc)
    assert pc==bad and (op(pc),arg(pc))==("ldi","r24, 0x00") and op(nxt(pc))=="ret"
    assert len(pg)==17

    sg=graph(snapshot)
    success,=(pc for pc in sg if (op(pc),arg(pc))==("ldi","r24, 0x01"))
    failure,=(pc for pc in sg if (op(pc),arg(pc))==("ldi","r24, 0x00"))
    ret,=(pc for pc in sg if op(pc)=="ret")
    bypass=nx.subgraph_view(sg,filter_node=lambda p:p not in (success,failure))
    assert not nx.has_path(bypass,snapshot,ret)
    for site in (success,failure):
        for pc in segment(sg,site,ret):
            if pc!=site:
                assert (op(pc),arg(pc)) in (("pop","r28"),("pop","r29"),("ret","")) or op(pc)=="rjmp"
    assert not nx.has_path(sg,failure,success) and not nx.has_path(sg,success,failure)
    good=nx.subgraph_view(sg,filter_node=lambda p:p!=failure)
    success_cycles=longest(good,snapshot,ret)
    full_snapshot=closed[labels[snapshot]+"+0x0"]
    assert success_cycles < full_snapshot

    g=graph(setter)
    start=call_site(g,progress)
    sc=call_site(g,snapshot)
    end,=(pc for pc in g if op(pc)=="sts" and arg(pc).startswith("0x0071,"))
    dominates(g,setter,start,end)
    dominates(g,setter,sc,end)
    cli,=(pc for pc in g if op(pc)=="cli" and nx.has_path(g,pc,start))
    dominates(g,setter,cli,start)
    # A positive publication can only follow nonzero progress and snapshot
    # results. Check the actual return-register tests and failure edges.
    pc=nxt(start)
    assert (op(pc),arg(pc))==("cpse","r24, r1") and op(nxt(pc))=="rjmp"
    assert not nx.has_path(g,nxt(nxt(pc)),end)
    pc=nxt(sc)
    assert (op(pc),arg(pc))==("and","r24, r24") and op(nxt(pc))=="breq"
    assert not nx.has_path(g,dest(nxt(pc)),end)
    coarse=longest(g,start,end)
    bound=longest(g,start,end,{snapshot:success_cycles})
    # WDI edge only after the same live-progress result; direct bit writes.
    wg=graph(ping)
    ws=call_site(wg,progress)
    pc=nxt(ws)
    assert (op(pc),arg(pc))==("and","r24, r24") and op(nxt(pc))=="breq"
    failure_exit=dest(nxt(pc))
    edges=[pc for pc in wg if op(pc) in ("sbi","cbi")]
    assert len(edges)==2
    for edge in edges:
        dominates(wg,ping,ws,edge)
        assert not nx.has_path(wg,failure_exit,edge)
    # pingWatchdog is invoked only from startup under its lock or the
    # non-nesting PWM ISR. The leaf itself has no SREG changes or calls
    # except the checked progress leaf.
    wdi=max(longest(wg,ws,e) for e in edges)
    return {"guardCycles":1024,"coarseGrantCycles":coarse,
            "successfulSnapshotCycles":success_cycles,"unrestrictedSnapshotCycles":full_snapshot,
            "progressCheckToGrantCycles":bound,"progressCheckToWdiCycles":wdi,
            "progressCallSite":hex(start),"grantCommitSite":hex(end),
            "snapshotCallSite":hex(sc),"wdiEdgeSites":[hex(pc) for pc in sorted(edges)],
            "guardSatisfied":0<max(bound,wdi)<1024}
