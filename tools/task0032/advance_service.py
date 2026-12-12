#!/usr/bin/env python3
"""Conditional lower Advance service curve for the actual Timer0 compare owner.

Separate the *supply* of completed vector21 services from arrival bounds
(advance_arrival.py) and the upper own-CPU charges (finite-window-demand.py).
This is not a workload admission or release proof. The service curve applies
only to a continuously armed, eligible busy window, not arbitrary signed debt.
A mismatched singleton can intentionally remain unarmed outside a drain.

For P completed pulses, charge P+2 complete cooldown/pulse blocks
including both boundary fragments. Each block has ceil(interval/254)
invocations and a full interval plus two timer ticks per chunk of wait:
one for the phase-safe OCR offset and one from equality to visible OCF.
Each direction alignment contributes its own invocation and 42 timer ticks.
Charge every alignment including possible carry-in separately. The one
initial direction charge also covers a reset that conservatively restarted
40 ticks before a continuously eligible epoch. This cover
requires continuously eligible debt and stable calibration; it is not an
admission proof. All unavailable wall cycles must be covered independently.
"""
import argparse
import hashlib
import heapq
import json
from pathlib import Path
import re
import zipfile
from timer0_compare import compare_times

BOARDS = ("RF1000", "RF2000", "RF2000v2", "RF2000-X44")
PRESCALE = 64
ENTRY = 10
GUARD = 2
DIRECTION_DELAY = 40
MAX_INTERVAL = 0xffffffff
CHUNK = 254


def ceildiv(n, d):
    return -(-n // d)


def service_lower_bound(window, interval, own_cycles, competing_cycles,
                        direction_services, initial_direction_wait=True):
    """Integer lower bound, conditional on the explicit busy-window premises.

    competing_cycles is a proven upper envelope of *unavailable* wall cycles,
    not unused budget after subtracting known demand. It must include all
    relevant higher-priority execution, carry-in of other IRQs, foreground
    masked/delayed admission, in-flight/resumed instructions, and any other
    reason for not serving a visible enabled Compare A. Full other-work CPU
    bounds including carry-in may be used conservatively instead.
    direction_services counts all intersecting alignments, including partial.
    initial_direction_wait=False requires exclusion of both a carry-in DIR
    wait and a carry-in reset wait longer than the ordinary calibrated block.
    """
    assert all(type(v) is int for v in (window, interval, own_cycles,
                                      competing_cycles, direction_services))
    assert window > 0 and 1 <= interval <= MAX_INTERVAL and own_cycles > 0
    assert competing_cycles >= 0 and direction_services >= 0
    assert type(initial_direction_wait) is bool
    chunks = ceildiv(interval, CHUNK)
    normal = PRESCALE * (interval + 2*chunks)
    block = chunks * own_cycles + normal
    reverse = PRESCALE * (DIRECTION_DELAY + 2)
    unavailable = competing_cycles + (own_cycles + reverse) * (
        direction_services + int(initial_direction_wait))
    n = max(0, ceildiv(window - unavailable, block) - 2)
    return dict(windowCycles=window, intervalTicks=interval,
                ownInvocationUpperCycles=own_cycles,
                chunksPerPulse=chunks, pulseBlockUpperCycles=block,
                normalWaitUpperCycles=normal, directionWaitUpperCycles=reverse,
                competingUnavailableUpperCycles=competing_cycles,
                directionServiceUpper=direction_services,
                initialDirectionWaitPossible=initial_direction_wait,
                completeInvocationLower=n, completePulseLower=n,
                conditional=True, releaseProof=False)



def pending_admission_upper(irq, foreground):
    """Bound a visible enabled Compare A to IRQ selection, conditionally.

    At visibility execution is in foreground, Timer1 or a nonnested
    carry-in handler. Timer1 self-masks; a pending E wins at the next
    admissible boundary or the next normal gate. Only a path returning
    first can incur a foreground blackout and a fresh Timer1 prefix.
    Charge an already-selected interrupt as carry-in. The linked resume
    bounds include the instruction required after a nested RETI.
    """
    t1 = irq["17"]
    gate = t1["pendingAdvanceGate"]
    assert t1["unresolvedAdmissionMaskedCycles"] == 0
    assert t1["acyclicAdmissionMaskedBodyCycles"] > 0
    assert foreground["unresolvedContexts"] == 0
    assert foreground["changedReturnIContexts"] == 0
    assert foreground["maskedCalleesAllClosed"]
    assert gate["bodyToPendingAdmissionUpperCycles"] > 0
    assert foreground["continuousForegroundHeaterResponseCycles"] > 0
    assert foreground["maxInFlightInstructionCycles"] > 0
    blockers = {}
    for vector in ("21", "22", "23", "25", "26", "32"):
        q = irq[vector]
        assert q["unresolvedOwnCpuCycles"] == 0 and not q["interruptOpenSites"]
        blockers[vector] = q["ownCpuBodyCycles"] + ENTRY
    charges = {
        "oneNonTimer1CarryIn": max(blockers.values()),
        "currentTimer1BlackoutIncludingEntry": t1["acyclicAdmissionMaskedBodyCycles"]+ENTRY,
        "oneForegroundBlackout": foreground["continuousForegroundHeaterResponseCycles"],
        "nextNormalTimer1PrefixIncludingEntry": gate["bodyToPendingAdmissionUpperCycles"]+ENTRY,
        "twoResumedInstructions": 2*foreground["maxInFlightInstructionCycles"],
    }
    paths = gate["resumePaths"]
    phase = irq["22"]["eventCostDiagnostic"]["phaseAndRearmDiagnostic"]
    assert set(phase["excludedEventCombination"]) == {"heaterFrame", "keyScan"}
    resumed = charges["twoResumedInstructions"]
    after_return = (charges["oneForegroundBlackout"] +
                    charges["nextNormalTimer1PrefixIncludingEntry"] + resumed)

    def context_bounds(pwm):
        lower = max(pwm, *(blockers[v] for v in ("23", "25", "26", "32")))
        cases = {"foregroundOrBeforeGate": after_return,
                 "carryReturningToForeground": max(lower, blockers["21"]) + after_return}
        for context, carry in (("afterGate", 0), ("afterE", blockers["21"]), ("afterLower", lower)):
            cases[context + "ThenOpen"] = carry + paths[context]["toOpen"] + resumed
            cases[context + "ThenReturn"] = carry + paths[context]["toReti"] + after_return
        return cases

    cases = context_bounds(blockers["22"])
    phase_cases = context_bounds(phase["phaseRestrictedPeakBodyCycles"] + ENTRY)
    legacy = sum(charges.values())
    general = min(legacy, max(cases.values()))
    return dict(pendingToSelectionUpperCycles=general,
                priorCoarseUpperCycles=legacy,
                byInterruptedContextUpperCycles=cases,
                phaseRestrictedContextUpperCycles=phase_cases,
                withReviewedPwmPhaseUpperCycles=min(general, max(phase_cases.values())),
                charges=charges, nonTimer1InvocationUpperCycles=blockers,
                conditional=True, releaseProof=False,
                premises=[
                    "only reviewed IRQ sources enabled; Timer1 sole higher priority and self-excluded",
                    "visible sticky OCF0A and OCIE0A continuously set until selection",
                    "normal eligible Timer1 entries; terminal and mechanical-block bypass excluded",
                    "foreground terminal shutdown/reset excluded; intact AVR clocks and object accesses",
                    "other handlers non-nesting; mandatory resumed instructions accounted",
                    "source and linked ownership reviewed for this exact image; not final P0 review",
                ])


def response_limited_lower_bound(window, interval, own_cycles, pending_latency,
                                 direction_services, initial_direction_wait=True):
    """Invert the busy-window cover using a per-pending response bound.

    At most N+2 compare waits, including the two partial edge services,
    are charged an additional pending-to-selection allowance. This is
    independent of the total competing-work-envelope method; intersect
    the two valid lower bounds when both premises hold.
    """
    assert type(pending_latency) is int and pending_latency >= 0
    row = service_lower_bound(window, interval, own_cycles+pending_latency, 0,
                              direction_services, initial_direction_wait)
    row["ownInvocationUpperCycles"] = own_cycles
    row["pendingToSelectionUpperCycles"] = pending_latency
    row["competingUnavailableUpperCycles"] = None
    row["boundType"] = "perPendingResponse"
    return row



def review_elapsed_arrival_source(z,root):
    """Pin the reviewed chronology, not unrelated source or image layout.

    The elapsed arrival upper bound requires more than a short W1C path:
    after every accepted compare there is either a fresh sample/offset/W1C
    or a disarm. A masked start may keep an imminent old target and its full
    remaining cooldown after clearing stale flags. A pulse begins a
    complete calibrated cooldown; all resets restart at least that wait and
    may restart the longer direction delay. The selected
    tool pulse writer must return after the physical falling edge.
    These reviewed source slices are intentionally narrow. Any changed
    owner behavior requires review of the arrival/supply proof before
    updating these fingerprints. Linked writer/value/ownership and
    valid-MMIO premises remain independently required.
    """
    spans=(
        ("HAL.cpp","// Compute the full-width bookkeeping before sampling",
         "\n#if !defined X19_PIN","1a7975dfb5a8bd5b632e573151bc2d3069b1f84ec3541ae6f77fd3486cd0af49"),
        # Task0043 6b859027 adds only nominalBalanceLocked(): a const,
        # IRQ-excluded int32(pending)-lead snapshot for SenseOffset. Removing
        # that getter/comment reproduces the qualified 60f7f0bc class exactly.
        # It changes no E state, timer register, rearm or pulse chronology;
        # actual foreground-mask/linked ownership bounds remain mandatory.
        # Task0044 changes when a fractional release is requested.
        # trackLead reads the locked balance and publishes through the same
        # setter. It cannot reset a clock or bypass armTimer. The OCR,
        # cooldown, disarm and compare owners are unchanged. Demand and the
        # longest blocked interval still require independent measurement.
        ("ExtrusionOutput.h","class ExtrusionOutput {",None,
         "fdcf5aef54f37159c8aacf32daa4c09b96139eb7c0f16fd4f2e17a6bf8c13ebb"),
        ("PhysicalEClock.h","constexpr uint32_t timerHz","\ninline uint32_t bits",
         "f1765a892305720d2e1128c68e6d3fdd3965270fb51e9617f94f10138b5dc8e4"),
        ("PhysicalEClock.h","inline uint8_t takeOffset","\n}\n}",
         "9527a396ef615198483a3ec6c2cf2bf053558f39535232e2e3d7bad66a338960"),
        # FastIO: the three tool STEP calls are exact typed replacements;
        # the template adds only a low-I/O static assertion and uses the same
        # immediate PORT/bit, with the entire assembly sequence unchanged.
        # Linked writer/response/ownership checks remain mandatory.
        ("Extruder.h","    static INLINE void timedStep",
         "\n    /** \\brief Activates the extruder stepper and sets the direction.",
         "66f04c8378d875329ae4dd1f5e5cb1247d1d708f47ca1f42b84c83df42de1b87"),
        ("HAL.h","    template<int PinNumber>\n    static inline INLINE void stepWithCount","\n    }",
         "acfdc045367f1142fd6b333c2f25be34a569564a6057b784966ed0905e308825"),
    )
    digests={}
    for name,start,end,expected in spans:
        source=z.read(root+name).decode()
        i=source.index(start)
        if end is None:
            # Retain the reviewed complete class and its exact terminator;
            # do not strip the new snapshot or ignore future owner changes.
            assert source.endswith("\n\n")
            j=len(source)-1
        else:
            j=source.index(end,i+len(start))
        actual=hashlib.sha256(source[i:j].encode()).hexdigest()
        assert actual==expected,(root,name,start,actual)
        digests[name+":"+start]=actual
    # All direct source assignments to these registers/aliases. Startup
    # is before the first eligible E pulse; runtime W1C touches only OCF0A.
    writes=[]
    for name in z.namelist():
        if not name.startswith(root) or not name.endswith((".h",".cpp",".ino")):
            continue
        source=z.read(name).decode()
        for m in re.finditer(r"\b(?:TIFR0|TCNT0|OCR0A|EXTRUDER_OCR)\s*(?:=|\|=|&=|\^=)(?!=)[^;]*;",source):
            writes.append((name[len(root):]," ".join(m[0].split())))
    assert sorted(writes)==sorted([
        ("FirmwareMain.cpp","TCNT0 = 0;"),
        ("FirmwareMain.cpp","TIFR0 = _BV(TOV0) | _BV(OCF0A) | _BV(OCF0B);"),
        ("HAL.cpp","TIFR0 = _BV(OCF0B);"),
        ("HAL.cpp","EXTRUDER_OCR = TCNT0 + offset;"),
        ("HAL.cpp","EXTRUDER_OCR = counter + nextPhysicalEOffset(cooldownRemaining_);"),
        ("HAL.cpp","TIFR0 = _BV(OCF0A);"),
        ("HAL.cpp","TIFR0 = _BV(OCF0A);"),
        ("HAL.cpp","TIFR0 = _BV(OCF0A);"),
    ]),(root,writes)
    return dict(reviewed=True,sourceSpanSha256=digests,directSourceAssignments=writes,
                linkedOwnershipStillRequired=True,releaseProof=False)

def phase_replay():
    """Exhaust fresh modulo compare offsets and every prescaler phase."""
    tested, shortest, shortest_flag = 0, None, None
    for chunk in range(1, CHUNK+1):
        for now in range(256):
            target = (now + chunk + 1) & 255
            ticks = (target-now) & 255
            assert ticks == chunk+1
            for phase in range(PRESCALE):
                sample=now*PRESCALE+phase
                equality,flag=compare_times(sample,ticks)
                clocks = equality-sample
                assert clocks >= chunk*PRESCALE+1
                assert (chunk+1)*PRESCALE+1 <= flag-sample <= (chunk+2)*PRESCALE
                shortest = clocks if shortest is None else min(shortest, clocks)
                shortest_flag = flag-sample if shortest_flag is None else min(shortest_flag,flag-sample)
                tested += 1
    assert shortest == 65 and shortest_flag == 129
    return dict(cases=tested, earliestEqualityAfterCounterReadCycles=shortest,
                earliestFlagAfterCounterReadCycles=shortest_flag,equalityToFlagCycles=PRESCALE)


def minimum_nonnested_body(ins, vector, end, branch_target, register_or_words):
    """Lower bound via shortest relaxed returning path; fail closed on unknown opcodes."""
    ordinary = set("add adiw and andi cbi cp cpc cpi dec eor in inc ld ldi lds movw nop out pop push sbc sbi sbiw st std sts sub subi".split())
    queue = [(0,vector)]
    visited = set()
    while queue:
        cycles,pc = heapq.heappop(queue)
        if pc in visited:
            continue
        visited.add(pc)
        assert vector <= pc < end, hex(pc)
        width,op,arg = ins[pc]
        if op == "reti":
            body_lower = cycles+4
            break
        next_pc = pc+width
        if op == "rjmp":
            targets = [branch_target(pc)]
        elif op in ("brcc","brcs","breq","brge","brlt","brne"):
            targets = [next_pc,branch_target(pc)]
        elif op in ("sbrc","sbrs","cpse"):
            targets = [next_pc,next_pc+ins[next_pc][0]]
        else:
            if op == "or":
                # AVR6 0010 10rd dddd rrrr falls through in one clock.
                word = register_or_words[pc]
                assert width == 2 and word & 0xfc00 == 0x2800, (hex(pc), word)
                rd, rr = (word >> 4) & 31, (word & 15) | ((word >> 5) & 16)
                operands = [value.strip() for value in arg.split(";", 1)[0].split(",")]
                assert operands == [f"r{rd}", f"r{rr}"], (hex(pc), operands)
            else:
                assert op in ordinary, (hex(pc),op)
            targets = [next_pc]
        lower = 2 if op in ("push","pop") else 1
        for target in targets:
            heapq.heappush(queue,(cycles+lower,target))
    else:
        raise AssertionError("no returning vector21 path")
    assert body_lower >= 65
    return body_lower


def linked_compare_paths(dump, table_ranges=()):
    """Close the short actual linked TCNT0-read -> OCR0A -> OCF0A W1C paths.

    Direct register site inventory only; source ownership, valid indirect
    memory accesses and atomic callers remain explicit premises. No inference
    from a sample of executed branches: both branch successors are traversed.
    Reject a changed instruction class/control transfer or unexpected writer.
    """
    labels = sorted((int(m[1],16),m[2]) for m in re.finditer(
        r"^([0-9a-f]+) <(.*)>:$", dump, re.M))
    # A73 verifies the switch destinations and the table words against the ELF.
    # Linear objdump may interpret one of those words as an MMIO instruction.
    table_words = {pc for start, end in table_ranges for pc in range(start, end, 2)}
    ins = {}
    register_or_words = {}
    for line in dump.splitlines():
        m = re.match(r"^\s*([0-9a-f]+):\t((?:[0-9a-f]{2} )+)\s*\t([.a-z][a-z0-9.]*)\s*(.*?)$", line)
        if m:
            pc = int(m[1], 16)
            if pc not in table_words:
                code = bytes.fromhex(m[2])
                ins[pc] = (len(code),m[3],m[4])
                if m[3] == "or":
                    register_or_words[pc] = int.from_bytes(code, "little")

    def owner(pc):
        return next(n for a,n in reversed(labels) if a <= pc)

    def args(pc):
        return [v.strip() for v in ins[pc][2].split(";")[0].strip().split(",")]

    def direct_write(pc, io):
        _,op,_ = ins[pc]
        a = args(pc)
        return (op in ("out","sbi","cbi") and int(a[0],0) == io or
                op == "sts" and int(a[0],0) == io+0x20)

    ocr = [pc for pc in ins if direct_write(pc,0x27)]
    assert len(ocr) == 2, ocr
    assert sum(owner(pc) == "__vector_21" for pc in ocr) == 1
    assert sum(owner(pc).startswith("ExtrusionOutput::startTimer(") for pc in ocr) == 1
    reads = [pc for pc,(_,op,_) in ins.items()
             if op == "in" and args(pc)[1] == "0x26"
             and (owner(pc) == "__vector_21" or
                  owner(pc).startswith("ExtrusionOutput::startTimer("))]
    assert len(reads) == 4, reads
    simple = {"in":1,"out":1,"mov":1,"sub":1,"ldi":1,"add":1,
              "cp":1,"cpi":1,"lds":2,"ori":1,"subi":1}
    restart_only = {"movw":1,"sbc":1,"cpc":1,"sts":2}
    def branch_target(pc):
        m = re.search(r";\s*0x([0-9a-f]+)\s*<",ins[pc][2])
        assert m, ins[pc]
        return int(m[1],16)

    def expect(pc, opcode, operands):
        assert ins[pc][1] == opcode and args(pc) == operands, (hex(pc), ins[pc])

    # Check the successful start from its first stale-flag clear. Subtraction
    # is eight-bit. BRCS after CPI 2 selects exactly distances zero and one.
    restart, = (pc for pc in reads if owner(pc) != "__vector_21")
    flag_reg = args(restart-4)[0]
    expect(restart-4, "ldi", [flag_reg, "0x02"])
    expect(restart-2, "out", ["0x15", flag_reg])
    sample_reg = args(restart)[0]
    old_reg = args(restart+2)[0]
    assert sample_reg != old_reg
    expect(restart+2, "in", [old_reg, "0x27"])
    expect(restart+4, "sub", [old_reg, sample_reg])
    expect(restart+6, "cpi", [old_reg, "0x02"])
    guard = restart+8
    assert ins[guard][1] == "brcs"
    keep = branch_target(guard)
    mask_reg = args(keep)[0]
    expect(keep, "ori", [mask_reg, "0x02"])
    expect(keep+2, "sts", ["0x006E", mask_reg])
    assert ins[keep+6][1] == "ret"
    # The taken branch reaches OCIE enable directly. Neither the physical
    # target nor remaining has a write in this path. Include the sample
    # and both cycles of the store when bounding the enable time.
    near = dict(oldDistanceTicks=[0,1], preclear=hex(restart-2),
                preclearThroughSampleUpperCycles=2, maskEnable=hex(keep+2),
                readThroughEnableUpperCycles=9)
    assert len({sample_reg,old_reg,mask_reg}) == 3
    # Resolve and verify the complete far-path offset calculation. In these
    # images r20:r23 holds R, r24:r27 holds the unsigned chunk. Match every
    # instruction and both branch destinations; fail closed on new codegen.
    # R == 0 uses offset 2 directly. Otherwise subtract min(R,254) from
    # the four bytes, then add 1 to that chunk for the modulo OCR offset.
    far = guard+2
    for i in range(4):
        load = far+4*i
        store = far+58+4*i
        reg = f"r{20+i}"
        address = args(load)[1]
        assert int(address,0) == int(args(far)[1],0)+i
        assert f"<Printer::extrusionOutput+0x{9+i:x}>" in ins[load][2]
        expect(load,"lds",[reg,address])
        expect(store,"sts",[address,reg])
        expect(far+18+2*i, "cp" if i == 0 else "cpc", [reg,"r1"])
        expect(far+32+2*i, "cpi" if i == 0 else "cpc", [reg,"0xFF" if i == 0 else "r1"])
        expect(far+42+2*i,"ldi",[f"r{24+i}","0xFE" if i == 0 else "0x00"])
        expect(far+50+2*i,"sub" if i == 0 else "sbc",[reg,f"r{24+i}"])
    expect(far+16,"ldi",["r24","0x02"])
    assert ins[far+26][1] == "breq" and branch_target(far+26) == far+76
    expect(far+28,"movw",["r26","r22"])
    expect(far+30,"movw",["r24","r20"])
    assert ins[far+40][1] == "brcs" and branch_target(far+40) == far+50
    expect(far+74,"subi",["r24","0xFF"])
    expect(far+76,"add",["r24",sample_reg])
    expect(far+78,"out",["0x27","r24"])
    expect(far+80,"ldi",["r24","0x02"])
    expect(far+82,"out",["0x15","r24"])
    assert keep == far+84

    # No caller-control branch or skip may enter after the clearing load.
    # Earlier admission checks either reject, converge on this load, or
    # continue in the prefix. The final RET is also a valid reject target.
    first = restart-4
    start, = (a for a,n in labels if n == owner(restart))
    for pc in (pc for pc in ins if start <= pc < first):
        width,op,_ = ins[pc]
        targets=[pc+width]
        if op == "rjmp" or op.startswith("br"):
            targets.append(branch_target(pc))
        elif op in ("sbrc","sbrs","cpse"):
            targets.append(pc+width+ins[pc+width][0])
        else:
            assert op in ("mov","sbiw","lds","or","ldi","cp","cpc","and","adiw"), (hex(pc),op)
        assert all(t <= first or t == keep+6 for t in targets), (hex(pc),targets)

    rows = []
    for read in sorted(reads):
        done = []
        def walk(pc, seen, clocks, written, previous):
            assert pc not in seen and clocks < 65, (hex(read),hex(pc))
            assert owner(pc) == owner(read), (hex(read),hex(pc))
            width,op,_ = ins[pc]
            a = args(pc)
            if direct_write(pc,0x15):
                assert op == "out" and written in ocr
                if read == restart:
                    assert pc+width == keep
                assert previous is not None
                assert ins[previous][1] == "ldi" and args(previous)[0] == a[1]
                assert int(args(previous)[1],0) == 2 # W1C only OCF0A
                done.append((clocks+1,written,pc))
                return
            if direct_write(pc,0x27):
                assert written is None and op == "out"
                written = pc
                if read == restart:
                    assert ins[previous][1] == "add"
                    assert args(previous) == [a[1],sample_reg]
            if pc == guard and read == restart:
                # The retained branch was checked separately above.
                succ = [(pc+width,1)]
            elif op in simple:
                succ = [(pc+width,simple[op])]
            elif op in restart_only and read == restart:
                succ = [(pc+width,restart_only[op])]
            elif op in ("brcs","brcc") or (op == "breq" and read == restart):
                succ = [(pc+width,1),(branch_target(pc),2)]
            elif op == "rjmp":
                succ = [(branch_target(pc),2)]
            else:
                raise AssertionError((hex(pc),ins[pc]))
            for nxt,cost in succ:
                walk(nxt,seen|{pc},clocks+cost,written,pc)
        walk(read,set(),0,None,None)
        assert done and len({(w,c) for _,w,c in done}) == 1
        worst = max(v[0] for v in done)
        assert worst < (GUARD-1)*PRESCALE+1
        rows.append(dict(owner=owner(read),counterRead=hex(read),
                         compareWrite=hex(done[0][1]),flagClear=hex(done[0][2]),
                         readThroughClearUpperCycles=worst,paths=len(done)))
        if read == restart:
            rows[-1]["retainedTarget"] = near
    assert {int(r["compareWrite"],16) for r in rows} == set(ocr)
    # A retained wake may already be visible at mask enable. Bound the
    # shortest actual nonnested vector body independently of timer targets.
    # Every ordinary instruction is charged only one clock, PUSH/POP two.
    # Both successors of branches/skips are possible and RETI costs four.
    vector, = (a for a,n in labels if n == "__vector_21")
    end = min(a for a,n in labels if a > vector)
    body_lower = minimum_nonnested_body(ins, vector, end, branch_target, register_or_words)
    return rows, body_lower


def minimum_body_controls():
    # OR is a one-cycle non-control instruction, not a new interrupt-open
    # or transfer instruction. Exercise the same linked shortest-path
    # walker on a small independent fixture. Preserve the 65-cycle gate.
    ops = ["push"]*16 + ["or"] + ["pop"]*16 + ["reti"]
    ins = {2*i:(2,op,"") for i,op in enumerate(ops)}
    ins[32] = (2,"or","r0, r0")
    or_words = {32:0x2800}
    def no_target(pc):
        raise AssertionError(("unexpected transfer",pc))
    end = 2*len(ops)
    assert minimum_nonnested_body(ins,0,end,no_target,or_words) == 69
    for changes,target,words in (({32:(2,"sei","")},no_target,or_words),
                                 ({32:(2,"call","")},no_target,or_words),
                                 ({0:(2,"rjmp","")},lambda pc:end-2,or_words),
                                 ({32:(2,"or","r1, r0")},no_target,or_words),
                                 ({},no_target,{32:0x9400})):
        try:
            minimum_nonnested_body({**ins, **changes},0,end,target,words)
        except AssertionError:
            pass
        else:
            raise AssertionError(("invalid minimum-body mutation",changes))
    return 6


def self_test():
    minimum_body_controls()
    # Exhaust finite-window arithmetic at the exact upper-cover boundary.
    # This proves the inversion/rounding, not the physical premises.
    tested = 0
    for interval in (1,2,36,254,255,100000,MAX_INTERVAL):
        for cost in (170,173,199):
            for n in range(20):
                for h in range(5):
                    for b in (0,500,50000):
                        for initial in (False,True):
                            k = ceildiv(interval,CHUNK)
                            d = k*cost + PRESCALE*(interval+2*k)
                            r = cost+PRESCALE*(DIRECTION_DELAY+2)
                            w = b+(n+2)*d+(h+int(initial))*r
                            for window in (w-1,w,w+1):
                                lower = service_lower_bound(window,interval,cost,b,h,initial)
                                assert lower["completeInvocationLower"] == n+(window>w)
                                assert lower["completePulseLower"] <= lower["completeInvocationLower"]
                                tested += 1
    return tested


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive",type=Path,required=True)
    p.add_argument("--archive-sha256",required=True)
    p.add_argument("--irq-report",type=Path,required=True)
    p.add_argument("--a73-report",type=Path,required=True)
    p.add_argument("--tested-merge",required=True)
    p.add_argument("--window-cycles",type=int)
    p.add_argument("--interval",type=int)
    p.add_argument("--competing-cycles",type=int)
    p.add_argument("--direction-services",type=int)
    a = p.parse_args()
    optional = (a.window_cycles,a.interval,a.competing_cycles,a.direction_services)
    assert all(v is None for v in optional) or all(v is not None for v in optional)
    assert hashlib.sha256(a.archive.read_bytes()).hexdigest() == a.archive_sha256
    report = json.loads(a.irq_report.read_text())
    assert report["sha256"] == a.archive_sha256 and report["testedMerge"] == a.tested_merge
    a73 = json.loads(a.a73_report.read_text())
    assert a73["archiveSha256"] == a.archive_sha256 and a73["merge"] == a.tested_merge
    assert not a73["archiveFailures"]
    result = dict(sha256=a.archive_sha256,testedMerge=a.tested_merge,
                  phaseReplay=phase_replay(),arithmeticCases=self_test(),boards={},
                  premises=["intact Timer0 normal /64, OCF0A sticky and no other owner clears it",
                    "atomic startTimer and nonnested vector21, valid MMIO/object accesses",
                    "continuous armed eligible debt, no inhibit/disable/reset/disarm-only service",
                    "stable interval and fitted valid E pulse output owner",
                    "explicit unavailable-cycle and alignment count envelopes include carry-in",
                    "one pre-window direction or longer reset wait charged unless independently excluded"],
                  releaseProof=False)
    with zipfile.ZipFile(a.archive) as z:
        assert json.loads(z.read("summary.json"))["sha"] == a.tested_merge
        for board in BOARDS:
            root = board+"/build/sketch/"
            hal = z.read(root+"HAL.cpp").decode()
            extruder = z.read(root+"Extruder.cpp").decode()
            output = z.read(root+"ExtrusionOutput.h").decode()
            assert "advanceDirectionDelay = 40" in output
            for anchor in ("advanceCompareGuard = 2",
                           "EXTRUDER_OCR = TCNT0 + offset;",
                           "PhysicalEClock::takeOffset(remaining)",
                           "TCCR0B = _BV(CS01) | _BV(CS00)","EXTRUDER_TCCR = 0"):
                assert anchor in hal,(board,anchor)
            assert "PhysicalEClock::prepareInterval(" in extruder
            assert "advanceStepDelay(" not in hal and "scheduleAdvanceCompare(" not in hal
            irq = report["boards"][board]["21"]
            assert irq["unresolvedOwnCpuCycles"] == 0 and irq["interruptOpenSites"] == 0
            c = irq["ownCpuBodyCycles"]+ENTRY
            a73_board = a73["boards"][board]
            listing = z.read(board+"/disassembly.txt")
            assert hashlib.sha256(listing).hexdigest() == a73_board["hashes"]["disassembly.txt"]
            table_ranges = a73_board.get("verifiedSwitchTableRanges", ())
            assert not table_ranges or len(table_ranges) == a73_board["verifiedSwitchTables"]
            paths, body_lower = linked_compare_paths(listing.decode(), table_ranges)
            elapsed_source=review_elapsed_arrival_source(z,root)
            elf = hashlib.sha256(z.read(board+"/build/Repetier.ino.elf")).hexdigest()
            assert a73_board["hashes"]["build/Repetier.ino.elf"] == elf
            admission = pending_admission_upper(report["boards"][board],
                                                a73_board["foregroundMask"])
            latency = admission["pendingToSelectionUpperCycles"]
            kept, = (p["retainedTarget"] for p in paths if "retainedTarget" in p)
            # Equality precedes the visible flag by one timer tick. Before
            # the register can match a second time, the selected handler has
            # already rearmed from a fresh sample or disarmed. The retained
            # first flag may precede enable by part of the nine-clock path.
            flag_to_rearm = kept["readThroughEnableUpperCycles"] + latency + c
            next_equality = (256-1)*PRESCALE
            assert flag_to_rearm < next_equality
            curve = None if optional[0] is None else service_lower_bound(
                a.window_cycles,a.interval,c,a.competing_cycles,a.direction_services)
            response = None if optional[0] is None else response_limited_lower_bound(
                a.window_cycles,a.interval,c,latency,a.direction_services)
            result["boards"][board] = dict(ownInvocationUpperCycles=c,
                linkedComparePaths=paths,elfSha256=elf,pendingAdmission=admission,
                minimumOwnBodyCycles=body_lower,
                flagToRearmOrDisarmUpperCycles=flag_to_rearm,
                flagToNextUnchangedEqualityCycles=next_equality,
                elapsedArrivalSourceReview=elapsed_source,
                responseLimitedExamples10ms=[
                    response_limited_lower_bound(160000,ticks,c,latency,0)
                    for ticks in (1,2,15,36,254,255,100000,MAX_INTERVAL)],
                conditionalCurve=curve, conditionalResponseCurve=response,
                conditionalCombinedPulseLower=None if curve is None else
                  max(curve["completePulseLower"],response["completePulseLower"]))
    print(json.dumps(result,indent=2))


if __name__ == "__main__":
    main()
