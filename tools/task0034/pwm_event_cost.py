"""PWM full-path cycle envelopes classified by linked event sites.

No execution probability assumed. Counter frequency premises are explicit
source ownership requirements, not inferred from path frequency in the CFG.
This is a CPU-demand diagnostic, separate from the peak admission bound.
"""
import hashlib
import re
import networkx as nx


# The private Task0032 alternate-scan image admits a key scan on every
# heater frame. Its peak bound must include all graph combinations.
ALTERNATE = "54309a73e382debbd49b7b3dbc30359e868802a7fc47caa23db708272ba6d598"


def phase_and_rearm(z, prefix, hal, graph, root, ins, cost, markers):
    """Independently checked counter correlation and OCR0B write prefix.

    Keep the unrestricted CFG and all fault paths. Bit 2 is clear after
    a frame starts at zero and the counter advances by two. Bit 1 is
    set in that situation. This is not a general alias proof.
    """
    i=hal.index("ISR(PWM_TIMER_VECTOR) {")
    j=hal.index("} // ISR(PWM_TIMER_VECTOR)",i)+len("} // ISR(PWM_TIMER_VECTOR)")
    digest=hashlib.sha256(hal[i:j].encode()).hexdigest()
    # Reviewed vectors preserve the private heater counter, its unique +2
    # update, heater-frame and key guards, and the same OCR0B rearm.
    # X24 revision (PR #140, 8a3b9dd8, canonical #1980): the removed fan
    # frame byte shrinks pwm_pos_set, the new fan state is separate scalar
    # storage, and the kick countdown moves from the 10-ms block to the
    # fan branch. No heater-phase access or event-rate premise changes.
    # Still prove the guards, unique store, dominance, r1 and rearm below
    # on every linked image; never infer timing from this source hash.
    assert digest in {
        ALTERNATE,
        "1383299696374d42bf2998a26455e850e64e2c9ef5881cc4d706d0b76f5f7dc3",
        "955c805eaed0b97e3b80fa554e89ddcfa2cc5355f8e6898300911721c22ce08e",
        "3b550669233403ca9fe0e4ffefb9664dc86a3dd2e175da6e1d9bb06dbf263413",
        # #159: only four fixed heater/part-fan connector names change.
        # All four exact #2071 vector source spans independently normalize
        # byte-identically to the previous reviewed vector. Check the actual
        # linked dominance, counter and OCR0B chronology below as before.
        "9b5c54692d0e3a752adf8e846cef384b221d20539f661a19d07ddf7cd10c42b7",
        # #160: all thirteen WRITE calls become the same typed pin
        # operations. Exact source substitution against the previous
        # span preserves every other byte, including fanPhase++ and
        # private heater counter logic. Recompute linked costs below.
        "9d092615a42c16a48e49c32a72d7b4821cee692965ce0be7b5d329126e373d9c",
    }, (prefix, digest)
    # Both cooler branches moved out of the vector. They receive only the
    # cooler phase, never the heater counter whose correlation is proved here.
    cooler=z.read(prefix+"build/sketch/HotendCoolers.cpp").decode()
    cooler_pwm=cooler[cooler.index("void beginPwmFrame() {"):]
    cooler_digest=hashlib.sha256(cooler_pwm.encode()).hexdigest()
    assert cooler_digest in {
        "538e3c5df672eb0938ff0975e346564f98d7e1710f5b58929b894892ab688b6a",
        # #160: the four cooler PWM WRITE operations alone become
        # Pin::high/low; no phase or frame-state change.
        "d9c6fef3b2abc6e09158a6a4f29e63cc0edb08a190c871879d6c057d863126f4",
    },(prefix,cooler_digest)
    assert len(re.findall(r"\bpwm_count_heater\b",hal))==7
    assert not re.search(r"&\s*pwm_count_heater\b",hal)
    symbols=z.read(prefix+"symbols.txt").decode()
    addr,=[int(a,16)-0x800000 for a in re.findall(
        r"^([0-9a-f]+) 00000001 [bB] __vector_22::pwm_count_heater$",symbols,re.M)]
    assert addr>=0x200
    reached={x[0] for x in graph}
    def args(pc):
        return tuple(v.strip().lower() for v in ins[pc][2].split(";")[0].split(","))
    loads=[p for p in reached if ins[p][1]=="lds" and int(args(p)[1],0)==addr]
    stores=[p for p in reached if ins[p][1]=="sts" and int(args(p)[0],0)==addr]
    store,=stores
    def load_follow(op,operand):
        p,=[p for p in loads if ins[p+4][1]==op and args(p+4)==("r24",operand)]
        assert ins[p][0]==4 and args(p)[0]=="r24" and ins[p+4][0]==2
        return p
    frame=load_follow("cpse","r1")
    key=load_follow("sbrs","1" if digest==ALTERNATE else "2")
    update=load_follow("subi","0xfe")
    assert store==update+6 and args(store)[1]=="r24"
    assert ins[store][0]==4
    for p in (frame,key):
        assert ins[p+6][1]=="rjmp" and ins[p+6][0]==2
        assert {y[0] for x in graph if x[0]==p+4 for y in graph.successors(x)}=={p+6,p+8}
    # Every linked event must pass its actual guard's skip edge. Every
    # key test must follow the unique update; frame admission precedes it.
    def dominates_pc(a,b):
        assert a in reached and b in reached and a!=root[0]
        g=graph.subgraph(x for x in graph if x[0]!=a)
        assert not any(x[0]==b for x in nx.descendants(g,root)),(prefix,hex(a),hex(b))
    dominates_pc(frame,frame+4)
    dominates_pc(frame+8,next(iter(markers["heaterFrame"])))
    dominates_pc(frame+4,store)
    dominates_pc(update,store)
    dominates_pc(store,key)
    dominates_pc(key,key+4)
    # Mark admission to the verified key-scan arm, not an optional
    # out-of-line call to ui_check_keys(). LTO can inline that function
    # when the last other caller is removed (M3912 raw Play polling).
    # The pinned HAL span has exactly this key-scan guard. Every entry
    # into the linked true arm must take its bit-set skip edge.
    key_entry=key+8
    dominates_pc(key+4,key_entry)
    assert all({p[0] for p in graph.predecessors(x)}=={key+4}
               for x in graph if x[0]==key_entry), (prefix,"alternate key-scan entry")
    assert all(dict(x[4]).get(1)==0 for x in graph if x[0]==frame+4)

    # Deadline is to the actual next OCR write, not to the return of
    # this vector. Require the exact linked +64 mod 256 chronology.
    rearm,=[p for p in reached if ins[p][1]=="out" and args(p)[0]=="0x28"]
    reg=args(rearm)[1]
    assert ins[rearm-4][1]=="in" and args(rearm-4)==(reg,"0x28")
    assert ins[rearm-2][1]=="subi" and args(rearm-2)==(reg,"0xc0")
    for x in graph:
        if x[0] in (rearm-2,rearm):
            assert {p[0] for p in graph.predecessors(x)}=={x[0]-2}
    # Stop at the first write; every reachable RETI must have passed it.
    longest={root:0};write=[]
    for x in nx.topological_sort(graph):
        if x not in longest:continue
        n=longest[x]+cost(ins[x[0]][1])
        if x[0]==rearm:
            write.append(n);continue
        assert graph.out_degree(x)>0,(prefix,"return without OCR0B rearm")
        for y in graph.successors(x):
            longest[y]=max(longest.get(y,0),n)
    assert write
    return key_entry, dict(counterSramAddress=hex(addr),counterFrameTest=hex(frame+4),
                counterUpdate=hex(store),counterKeyTest=hex(key+4),
                sourceSpanSha256=digest,coolerPwmSourceSha256=cooler_digest,
                excludedEventCombination=[] if digest==ALTERNATE else ["heaterFrame","keyScan"],
                ocr0bWrite=hex(rearm),bodyThroughOcr0bWriteUpperCycles=max(write),
                compareSpacingCycles=4096,entryCyclesExcluded=True,
                compareFlagDelayCycles=64,visibleFlagToNextEqualityCycles=4032,
                rearmMustPrecedeNextEquality=True,
                rearmChronologyPremise="steady OCR0B+=64 sequence, intact /64 clock; startup pending flags require separate initialization",
                conditionalOnValidObjectAccesses=True,releaseProof=False)


def event_costs(z, prefix, graph, root, ins, labels, cost, target):
    hal = z.read(prefix+"build/sketch/HAL.cpp").decode()
    # Keep the independent 32-conversion event-rate premise, including
    # historical artifacts with the previous literal batch condition.
    adc_batch_anchor = "if (count >= 32)"
    if '#include "TemperatureAdcDomain.h"' in hal.splitlines():
        domain = z.read(prefix+"build/sketch/TemperatureAdcDomain.h").decode()
        assert "constexpr uint8_t SamplesPerBatch = 32;" in domain.splitlines(), (
            prefix, "changed ADC batch contract")
        adc_batch_anchor = "if (count >= TemperatureAdcDomain::SamplesPerBatch)"
    i=hal.index("ISR(PWM_TIMER_VECTOR) {")
    j=hal.index("} // ISR(PWM_TIMER_VECTOR)",i)+len("} // ISR(PWM_TIMER_VECTOR)")
    alternate=hashlib.sha256(hal[i:j].encode()).hexdigest()==ALTERNATE
    key_guard="if (pwm_count_heater & heaterPwmStep)" if alternate else "if (pwm_count_heater & 4)"
    for anchor in ("constexpr uint8_t heaterPwmStep = 2;",
                   "if (pwm_count_heater == 0)", "pwm_count_heater += heaterPwmStep;",
                   "if(--compensationCountdown==0)", "compensationCountdown=longCompensationPeriod?63:62;",
                   "const uint8_t count = temperatureAdcCount + 1;", adc_batch_anchor,
                   "temperatureAdcCount = 0;", key_guard):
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
        if op=="sts" and int(a[0],0)==adc[0] and a[1]=="r1":
            markers["adcPublication"].add(pc)
    assert all(len(markers[k])==1 for k in names if k!="keyScan"), (prefix,markers)
    key_entry,phase=phase_and_rearm(z,prefix,hal,graph,root,ins,cost,markers)
    markers["keyScan"].add(key_entry)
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
    forbidden=(1<<names.index("heaterFrame")) | (1<<names.index("keyScan"))
    if alternate:
        # Include every combination including the frame and the scan.
        assert not phase["excludedEventCombination"]
        assert any(m&forbidden==forbidden for m in complete)
        feasible=complete
    else:
        feasible={m:n for m,n in complete.items() if m&forbidden!=forbidden}
        assert feasible and len(feasible)<len(complete)
    phase["phaseRestrictedPeakBodyCycles"]=max(feasible.values())
    return {"phaseAndRearmDiagnostic":phase,"eventSites":{k:hex(next(iter(v))) for k,v in markers.items()},
            "pathClasses":[{"events":[k for i,k in enumerate(names) if m&(1<<i)],
                            "bodyCycles":n} for m,n in sorted(complete.items())],
            "peakBodyCycles":max(complete.values()),"baseBodyCycles":base,
            "eventSurchargeCycles":dict(zip(names,extra)),
            "candidateMinAverageSpacingInvocations":dict(zip(names,spacing)),
            "candidateSustainedCyclesPerInvocation":base+sum(n/d for n,d in zip(extra,spacing)),
            "entryCyclesExcluded":True,"releaseProof":False}
