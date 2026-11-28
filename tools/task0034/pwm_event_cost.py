"""PWM full-path cycle envelopes classified by linked event sites.

No execution probability assumed. Counter frequency premises are explicit
source ownership requirements, not inferred from path frequency in the CFG.
This is a CPU-demand diagnostic, separate from the peak admission bound.
"""
import re
import networkx as nx


def event_costs(z, prefix, graph, root, ins, labels, cost, target):
    hal = z.read(prefix+"build/sketch/HAL.cpp").decode()
    for anchor in ("constexpr uint8_t heaterPwmStep = 2;",
                   "if (pwm_count_heater == 0)", "pwm_count_heater += heaterPwmStep;",
                   "if(--compensationCountdown==0)", "compensationCountdown=longCompensationPeriod?63:62;",
                   "const uint8_t count = temperatureAdcCount + 1;", "if (count >= 32)",
                   "temperatureAdcCount = 0;", "if (pwm_count_heater & 4)"):
        assert anchor in hal, (prefix, "changed PWM event contract", anchor)
    assert nx.is_directed_acyclic_graph(graph), (prefix, "cyclic PWM graph")
    # IRQ graph overapproximates normal and fault paths. Classify real
    # machine sites, not source comments or guessed branch probabilities.
    names = ("heaterFrame", "compensation", "adcPublication", "keyScan")
    by_address = {a:n for n,a in labels.items()}
    symbols = z.read(prefix+"symbols.txt").decode()
    adc = [int(a,16)-0x800000 for a,n in re.findall(
        r"^([0-9a-f]+) 00000001 [bB] (.+)$",symbols,re.M)
        if "temperatureAdcCount" in n]
    assert len(adc)==1 and adc[0]>=0x200
    markers={k:set() for k in names}
    for pc in {s[0] for s in graph}:
        _,op,arg=ins[pc]
        a=arg.split(";")[0].strip().split(", ")
        if op in ("call","rcall"):
            name=by_address.get(target(arg),"")
            if name.startswith("(anonymous namespace)::checkHeaterLeases()"):
                markers["heaterFrame"].add(pc)
            if name.startswith("(anonymous namespace)::pingWatchdog()"):
                markers["compensation"].add(pc)
            if name.startswith("UIDisplay::ui_check_keys(int&)"):
                markers["keyScan"].add(pc)
        if op=="sts" and int(a[0],0)==adc[0] and a[1]=="r1":
            markers["adcPublication"].add(pc)
    assert all(len(sites)==1 for sites in markers.values()), (prefix,markers)
    bits={next(iter(markers[k])):1<<i for i,k in enumerate(names)}
    assert len(bits)==len(names)
    # Longest full path for every exactly observed subset. Merging at the
    # same machine state and event set cannot undercount a path.
    pending={root:{0:0}}
    complete={}
    for state in nx.topological_sort(graph):
        incoming=pending.pop(state,{})
        if not incoming:
            continue
        bit=bits.get(state[0],0)
        charged={}
        for mask,n in incoming.items():
            assert not (mask&bit), (prefix,"repeated PWM event site",state[0])
            m=mask|bit
            charged[m]=max(charged.get(m,0),n+cost(ins[state[0]][1]))
        children=list(graph.successors(state))
        if not children:
            assert ins[state[0]][1]=="reti", (prefix,"PWM non-RETI exit")
            for m,n in charged.items():
                complete[m]=max(complete.get(m,0),n)
        for child in children:
            dest=pending.setdefault(child,{})
            for m,n in charged.items():
                dest[m]=max(dest.get(m,0),n)
    assert 0 in complete and all(any(m&(1<<i) for m in complete) for i in range(len(names)))
    # Subset closure gives a monotone function: C(S) is the worst cost of
    # any path with only events in S. Max marginal per event is a proven
    # additive envelope for all subsets, not the sum of separate full ISRs.
    size=1<<len(names)
    closure=[max(n for m,n in complete.items() if not (m&~s)) for s in range(size)]
    base=closure[0]
    extra=[max(closure[s|(1<<i)]-closure[s] for s in range(size) if not s&(1<<i))
           for i in range(len(names))]
    assert all(n<=base+sum(extra[i] for i in range(len(names)) if m&(1<<i))
               for m,n in complete.items())
    # Rates per serviced PWM invocation; arbitrary phase requires additive
    # carry-in in a finite window. These are source-derived candidate rates,
    # subject to final clock/event-owner review. No rare-fault path discarded.
    spacing=(128,62,32,2)
    return {"eventSites":{k:hex(next(iter(v))) for k,v in markers.items()},
            "pathClasses":[{"events":[k for i,k in enumerate(names) if m&(1<<i)],
                            "bodyCycles":n} for m,n in sorted(complete.items())],
            "peakBodyCycles":max(complete.values()),"baseBodyCycles":base,
            "eventSurchargeCycles":dict(zip(names,extra)),
            "candidateMinAverageSpacingInvocations":dict(zip(names,spacing)),
            "candidateSustainedCyclesPerInvocation":base+sum(n/d for n,d in zip(extra,spacing)),
            "entryCyclesExcluded":True,"releaseProof":False}
