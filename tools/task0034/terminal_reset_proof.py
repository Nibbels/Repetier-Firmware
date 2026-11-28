"""Verify the linked terminal heater-off transition, not just its name.

The recognized instruction sequence is deliberately narrow; changed code
generation must be reviewed. The normal thermal-emergency return branch
is not exempted. The two terminal endpoints are classified only when the
foreground CFG establishes dominance of the complete shutdown prefix.
"""
import re
from lease_gpio_latency import fail_leaf


def symbol(symbols, name, size):
    matches = [int(a, 16)-0x800000 for a, n, s in
               re.findall(r"^([0-9a-f]+) ([0-9a-f]+) [bB] (.+)$", symbols, re.M)
               if name in s and int(n,16)==size]
    assert len(matches)==1 and matches[0]>=0x200, (name,matches)
    return matches[0]


def verify(board, ins, labels, symbols, target, cost):
    dual = board in ("RF2000", "RF2000v2")
    n = 3 if dual else 2
    addr = {name:pc for pc,name in labels.items()}
    failed = symbol(symbols, "heaterLeaseFailed", 1)
    progress = symbol(symbols, "heaterGrantProgress", 1)
    duty = symbol(symbols, "requestedDuty", n+2)
    active = symbol(symbols, "watchdogActive", 1)
    started = symbol(symbols, "watchdogStarted", 1)
    leaf = fail_leaf(labels)
    pc = leaf
    cycles = 0

    def take(op, arg=None):
        nonlocal pc,cycles
        w, actual, text = ins[pc]
        actual_arg = text.split(";")[0].strip()
        assert actual==op and (arg is None or actual_arg==arg), (
            board,hex(pc),op,arg,actual,actual_arg)
        old = pc
        pc += w
        cycles += cost(op)
        return old,actual_arg,text

    def direct(op, address, reg):
        _,a,_=take(op)
        fields=a.split(", ")
        assert len(fields)==2
        if op=="lds":
            assert fields[0]==reg and int(fields[1],0)==address
        else:
            assert int(fields[0],0)==address and fields[1]==reg

    take("ldi","r24, 0x01")
    direct("sts",failed,"r24")
    direct("sts",progress,"r1")
    take("cbi","0x05, 4")
    if board!="RF2000-X44":
        take("ldi","r30, 0x02")
        take("ldi","r31, 0x01")
        take("ld","r24, Z")
        take("andi","r24, 0xDF" if board=="RF1000" else "r24, 0xBF")
        take("st","Z, r24")
    if board!="RF1000":
        take("cbi","0x0e, 2")
    all_low_cycles=cycles
    # The reviewed compiler emits either direct STS or a fixed Z base plus
    # consecutive zero stores. Check the actual SRAM symbol, not comments.
    if ins[pc][1]=="ldi":
        _,a,_=take("ldi");lo,low=a.split(", ")
        _,a,_=take("ldi");hi,high=a.split(", ")
        assert (lo,hi)==("r30","r31") and int(low,0)+256*int(high,0)==duty
        take("st","Z, r1")
        for i in range(1,n):take("std","Z+"+str(i)+", r1")
    else:
        for i in range(n):direct("sts",duty+i,"r1")
    direct("sts",0x71,"r1")
    take("ret")
    leaf_cycles=cycles

    # Physical emergencyStop body (also tail-entered by LCD confirmation).
    # All instructions from CLI to the terminal wait are checked.
    pc=addr["Commands::emergencyStop()"]
    cycles=0
    _,a,_=take("lds")
    reg,adr=a.split(", ")
    # Phase is the first byte of the five-byte PrintJob object. A change
    # in compiler layout or in the loaded object must not silently pass.
    assert int(adr,0)==symbol(symbols,"Printer::printJob",5)
    if ins[pc][1]=="subi":
        # Task0032 adds the terminal transport phase immediately after
        # ThermalEmergency. Unsigned (phase - 5) < 2 selects exactly
        # phases 5 and 6, including byte wraparound for 0..4.
        take("subi",reg+", 0x05")
        take("cpi",reg+", 0x02")
        _,_,arg=take("brcs")
    else:
        # Keep the original thermal-only instruction contract for P0.
        take("cpi",reg+", 0x05")
        _,_,arg=take("breq")
    normal_return=target(arg)
    prefix=[]
    prefix.append(pc);take("cli")
    prefix.append(pc);direct("sts",active,"r1")
    cut_call=pc
    prefix.append(pc);_,_,arg=take("call");assert target(arg)==leaf
    cut_cycles=cycles+all_low_cycles
    prefix.append(pc);_,a,_=take("lds")
    reg,adr=a.split(", ");assert int(adr,0)==0x6e
    prefix.append(pc);take("andi",reg+", 0xFB")
    prefix.append(pc);direct("sts",0x6e,reg)
    prefix.append(pc);direct("sts",0x71,"r1")
    prefix.append(pc);direct("sts",0x91,"r1")
    prefix.append(pc);_,a,_=take("lds")
    reg,adr=a.split(", ");assert int(adr,0)==started
    prefix.append(pc);take("cpse",reg+", r1")
    loop=pc
    _,_,arg=take("rjmp");assert target(arg)==loop
    take("ldi","r31, 0x00");take("ldi","r30, 0x00")
    restart=pc;take("eicall")
    after_restart=pc;_,_,arg=take("rjmp");assert target(arg)==after_restart
    assert pc==normal_return
    take("ret")
    return {"leaf":leaf,"cutCall":cut_call,"requiredPrefix":prefix,
            "loop":loop,"restart":restart,"leafCycles":leaf_cycles,
            "leafAllLowCycles":all_low_cycles,"entryToAllLowCycles":cut_cycles,
            "normalReturn":normal_return}


def classify_graph(graph, calls, entry, proof):
    """Return a copy with only verified heater-off self-loops truncated."""
    import networkx as nx
    endpoints=[s for s in graph if s[0][0] in (proof["loop"],proof["restart"])]
    if not endpoints:return graph,[]
    for s in endpoints:
        assert s[1:]==(0,False), ("terminal not masked",s)
        expected={s} if s[0][0]==proof["loop"] else set()
        assert set(graph.successors(s))==expected, ("unexpected terminal exit",s)
        # Verify dominance in the *reachable context graph*, including
        # aliases/tail entries. Never exempt a function or SCC by name.
        for pc in proof["requiredPrefix"]:
            sites={v for v in graph if v[0][0]==pc}
            assert sites, ("missing terminal predecessor",hex(pc))
            if pc==proof["cutCall"]:
                assert all(calls.get(v)==(proof["leaf"],0) for v in sites)
            if entry not in sites:
                without=nx.subgraph_view(graph,filter_node=lambda v:v not in sites)
                assert not nx.has_path(without,entry,s), ("terminal bypass",hex(pc))
    result=graph.copy()
    for s in endpoints:
        if result.has_edge(s,s):result.remove_edge(s,s)
    return result,[hex(s[0][0]) for s in endpoints]


def self_test():
    import networkx as nx
    state=lambda pc:((pc,3,None,None),0,False)
    a,b,c,d,e=map(state,(0,2,4,6,8))
    proof={"requiredPrefix":[2,4],"cutCall":4,"leaf":100,"loop":6,"restart":8}
    g=nx.DiGraph([(a,b),(b,c),(c,d),(d,d),(c,e)])
    cleaned,sites=classify_graph(g,{c:(100,0)},a,proof)
    assert set(sites)=={"0x6","0x8"} and nx.is_directed_acyclic_graph(cleaned)
    for extra in ((a,d),(b,e),(d,a)):
        mutant=g.copy();mutant.add_edge(*extra)
        try:classify_graph(mutant,{c:(100,0)},a,proof)
        except AssertionError:pass
        else:raise AssertionError(("terminal bypass mutation",extra))
    try:classify_graph(g,{c:(100,1)},a,proof)
    except AssertionError:pass
    else:raise AssertionError("unmasked terminal cut accepted")
