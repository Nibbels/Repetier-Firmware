"""Bound Timer5 check -> heater grant and WDI edge on linked success paths.

The general fully-masked snapshot bound includes the third synchronization
which can only return false. Keep that failure path in the general blackout
bound, but reject it here only after proving the linked return-value branch.
No timing assumption about the number of hardware counter wraps is needed.
"""
import re
import networkx as nx


def helper_address(labels, name):
    # Only the observed LTO private-name suffix preserves this reviewed
    # helper identity; ambiguity or any other specialization needs review.
    pattern=re.escape(name)+r"(?: \[clone \.lto_priv\.[0-9]+\])?"
    matches=[pc for pc,label in labels.items() if re.fullmatch(pattern,label)]
    assert len(matches)==1, ("unique reviewed helper",name,matches)
    return matches[0]


def verify(ins, labels, target, cost, mask):
    names = {name:pc for pc,name in labels.items()}
    ordered = sorted(labels)
    closed = {r["function"]:r["fullyMaskedAcyclicCalleeCycles"] for r in mask["rows"]
              if r["entryI"] == 0 and r["fullyMaskedAcyclicCalleeCycles"] is not None}
    setter = names["HAL::setHeaterDuty(unsigned char, unsigned char, HAL::HeaterSample*)"]
    snapshot = helper_address(labels,"(anonymous namespace)::heaterClockSnapshot(unsigned int&)")
    progress = helper_address(labels,"(anonymous namespace)::watchdogProgressLive()")
    ping, = (pc for pc,name in labels.items() if name.startswith("(anonymous namespace)::pingWatchdog()"))

    def op(pc):
        return ins[pc][1]

    def arg(pc):
        return ins[pc][2].split(";")[0].strip()

    def nxt(pc):
        return pc+ins[pc][0]

    def dest(pc):
        return target(ins[pc][2])

    def graph(root, isr=False):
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
            if opcode == ("reti" if isr else "ret"):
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
        assert isr or nx.is_directed_acyclic_graph(g)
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
    assert len(pg)==18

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
    # PWM's only positive heater writes are in its frame-start block.
    # Prove linked return-value dominance and bound the whole successful
    # interval (including conservative costs for all reached masked calls).
    pwm = names["__vector_22"]
    vg = graph(pwm, isr=True)
    vp = call_site(vg,progress)
    check = helper_address(labels,"(anonymous namespace)::checkHeaterLeases()")
    vc = call_site(vg,check)
    pc=nxt(vp)
    assert (op(pc),arg(pc))==("cpse","r24, r1")
    assert op(nxt(pc))=="rjmp" and dest(nxt(pc))==vc
    fail=nxt(nxt(pc))
    assert op(fail)=="call" and "failHeaterLease()" in labels[dest(fail)] and nxt(fail)==vc
    pc=nxt(vc)
    assert (op(pc),arg(pc))==("and","r24, r24")
    branch=nxt(pc)
    # A short BREQ jumps directly to the zero-duty path. The equivalent
    # long form skips an RJMP on success. Prove the polarity in both cases.
    if op(branch)=="breq":
        failed=dest(branch)
        accepted=nxt(branch)
    else:
        assert op(branch)=="brne"
        rejected=nxt(branch)
        assert op(rejected)=="rjmp" and dest(branch)==nxt(rejected)
        failed=dest(rejected)
        accepted=dest(branch)
    high=[]
    for site in vg:
        if op(site)=="sbi" and arg(site) in ("0x05, 4","0x0e, 2"):
            high.append(site)
        if op(site)=="sts" and arg(site)=="0x0102, r24" and site-2 in ins:
            if (op(site-2),arg(site-2)) in (("ori","r24, 0x20"),("ori","r24, 0x40")):
                high.append(site)
    assert len(high) in (2,3)
    for site in high:
        dominates(vg,pwm,vc,site)
        dominates(vg,pwm,branch,site)
        assert nx.has_path(vg,accepted,site)
        assert not nx.has_path(vg,failed,site)
    # watchdogActive=false cannot have live demands: startup/stop ownership
    # reviewed on the same source+ELF pin. Active progress failure latches
    # heaterLeaseFailed, making checkHeaterLeases return false.
    rise=max(longest(vg,vp,site) for site in high)
    return {"pwmProgressToLastHighCycles":rise,"pwmHighSites":[hex(pc) for pc in sorted(high)],
            "guardCycles":1024,"coarseGrantCycles":coarse,
            "successfulSnapshotCycles":success_cycles,"unrestrictedSnapshotCycles":full_snapshot,
            "progressCheckToGrantCycles":bound,"progressCheckToWdiCycles":wdi,
            "progressCallSite":hex(start),"grantCommitSite":hex(end),
            "snapshotCallSite":hex(sc),"wdiEdgeSites":[hex(pc) for pc in sorted(edges)],
            "guardSatisfied":0<max(bound,wdi,rise)<1024}
