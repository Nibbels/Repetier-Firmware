#!/usr/bin/env python3
"""Pin Timer0 admission inputs; do NOT mistake a demand ledger for a response proof.

Inspect the exact canonical archive. Optional future same-image Task0032
16384-cycle ledger and independently reviewed blocked-interval envelope
enable a conditional sufficient arithmetic check. No scheduler changes.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import runpy
import sys
import zipfile

BOARDS=("RF1000","RF2000","RF2000v2","RF2000-X44")
PERIOD=16384
REGS={0x35:"TIFR0",0x44:"TCCR0A",0x45:"TCCR0B",0x46:"TCNT0",0x48:"OCR0B",0x6e:"TIMSK0"}
HIGH=("motionTimer1","advance","pwm")
# Each independent input is a bound on union of the named own-CPU intervals
# in any 16384-cycle window after a wrap, including boundary overlap.
TERMS=("initialMaskOrLowerPriorityCarryIn","flagVisibilityAndFinalSelection",
       "postRetiSeiAndOtherResumedAdmissionGaps","selectiveMaskOrOtherExclusions")

def digest(data):
    return hashlib.sha256(data).hexdigest()

def verified_listing(board,dump):
    """Use the same guarded switch-table decoder as the canonical A73 audit.

    Linear objdump includes jump-table words that look like MMIO writes or
    branches. Exclude only the exact byte ranges whose dispatch, index guard,
    helper and destinations are verified on this image; fail closed otherwise.
    """
    directory=Path(__file__).resolve().parent / "task0034"
    sys.path.insert(0,str(directory))
    try:
        fg=runpy.run_path(str(directory / "foreground-stack-depth.py"))
        switches=runpy.run_path(str(directory / "switch-table-guards.py"))
    finally:
        sys.path.pop(0)
    ins,tables,labels=fg["decode_linked"](dump,board)
    proof=switches["prove_tables"](ins,tables,labels,fg["target"])
    assert len(proof["tables"])==len(tables)
    ranges=[]
    for t in proof["tables"]:
        pc=int(t["dispatch"],16)
        assert len(tables[pc])==t["count"]
        start=pc+ins[pc][0]
        ranges.append((start,start+2*t["count"]))
    def data(pc):
        return any(start<=pc<end for start,end in ranges)
    executable={pc:i for pc,i in ins.items() if not data(pc)}
    return executable,labels,ranges,proof


def direct_writes(dump,table_ranges=()):
    # Direct-address discovery only. Do not claim absence of indirect MMIO
    # stores, aliasing, or proof of a register value from this listing.
    owner=None;rows=[]
    for line in dump.splitlines():
        m=re.match(r"^([0-9a-f]+) <(.*)>:$",line)
        if m:owner=m[2];continue
        m=re.match(r"^\s*([0-9a-f]+):\t(?:[0-9a-f]{2} )+\s*\t(out|sts|sbi|cbi)\s+0x([0-9a-fA-F]+),\s*(.*?)$",line)
        if not m:continue
        pc,op,address,operand=m.groups()
        if any(start<=int(pc,16)<end for start,end in table_ranges):continue
        addr=int(address,16)+(0 if op=="sts" else 0x20)
        if addr in REGS:
            rows.append(dict(address=hex(int(pc,16)),register=REGS[addr],owner=owner,
                             instruction=op,operand=operand.split(";")[0].strip()))
    return rows

def audit_timer0_source(z,board):
    """Pin explicit source owners, including aliases and clock-domain controls."""
    token=re.compile(r"\b(?:TIMSK0|TCCR0A|TCCR0B|TCNT0|TIFR0|OCR0B|OCF0B|PWM_OCR|EXTRUDER_TIMSK|EXTRUDER_TCCR|PWM_TCCR|PWM_TIMSK|TOIE0|TOV0|GTCCR|PRR0|PRTIM0|CLKPR|PSRSYNC|TSM)\b")
    expected={
        "AvrClock.cpp":{"TCNT0":2,"TIFR0":1,"TOV0":1},
        "ExtrusionOutput.h":{"EXTRUDER_TIMSK":2},
        "FirmwareMain.cpp":{"TIMSK0":2,"TCCR0B":2,"TCCR0A":1,"TCNT0":1,"OCR0B":1,"OCF0B":1,"TIFR0":1,"TOV0":1,"TOIE0":1},
        "HAL.cpp":{"EXTRUDER_TCCR":1,"TCCR0B":1,"EXTRUDER_TIMSK":4,"PWM_TCCR":1,"TIMSK0":1,"PWM_TIMSK":1,"PWM_OCR":1,"OCF0B":1,"TIFR0":5,"TCNT0":2},
        "HAL.h":{"EXTRUDER_TCCR":1,"TCCR0A":2,"EXTRUDER_TIMSK":1,"TIMSK0":2,"PWM_TCCR":1,"PWM_TIMSK":1,"PWM_OCR":1,"OCR0B":1},
    }
    prefix=board+"/build/sketch/"
    found={}
    for path in z.namelist():
        if path.startswith(prefix) and path.endswith((".h",".cpp",".ino")):
            source=z.read(path).decode()
            relative=path[len(prefix):]
            if relative=="PhysicalEClock.h":
                # This pure arithmetic header describes the caller's sample,
                # but must not acquire an MMIO owner. Recognize exactly the
                # documented comment, not arbitrary TCNT0 tokens or a file
                # exemption. Any additional token still fails the inventory.
                comment="// Precondition remaining > 0. Sample TCNT0 AFTER the previous rising"
                assert source.splitlines().count(comment)==1,(board,relative)
                source=source.replace(comment,"// Documented caller sample (not a register access).",1)
            hits=Counter(token.findall(source))
            if hits:found[relative]=dict(hits)
    assert found==expected,(board,found)
    output=z.read(prefix+"ExtrusionOutput.h").decode()
    output=" ".join(re.sub(r"/\*.*?\*/|//[^\n]*", "", output, flags=re.S).split())
    for stmt in ("const uint8_t mask = EXTRUDER_TIMSK;",
                 "if (wait < advanceDirectionDelay && direction_ && "
                 "(cooldownRemaining_ || (EXTRUDER_TIMSK & _BV(EXTRUDER_OCIE)))) "
                 "wait = advanceDirectionDelay;"):
        assert output.count(stmt)==1,(board,stmt)
    h=z.read(prefix+"HAL.cpp").decode()
    for stmt in ("EXTRUDER_TCCR = 0;","TCCR0B = _BV(CS01) | _BV(CS00);",
                 "PWM_TCCR = 0;","PWM_TIMSK |= (1 << PWM_OCIE);",
                 "TIMSK0 = 0;","EXTRUDER_TIMSK = mask | _BV(EXTRUDER_OCIE);"):
        assert h.count(stmt)==1,(board,stmt)
    assert h.count("EXTRUDER_TIMSK &= ~_BV(EXTRUDER_OCIE);")==2
    assert h.count("TIFR0 = _BV(OCF0A);")==3
    assert z.read(prefix+"FirmwareMain.cpp").decode().count("OCR0B = 64;")==1
    assert h.count("TIFR0 = _BV(OCF0B);")==h.count("PWM_OCR += 64;")==1
    return found

def audit_direct_values(board,dump,boot,terminal,decoded=None):
    """Check all direct Timer0 clock/mask/flag writes, not arbitrary aliases.

    Startup prefix is independently proved by cold_startup. The accepted
    runtime writes preserve TOIE0 until the separately verified terminal reset. Cold PWM admission clears only OCF0B. startTimer's
    mask argument is checked at every actual direct call/tail call; caller
    atomicity and absence of arbitrary indirect alias remain premises.
    """
    ins,labels,table_ranges,table_proof=decoded if decoded is not None else verified_listing(board,dump)
    def args(pc):
        return tuple(v.strip().lower() for v in ins[pc][2].split(";")[0].split(","))
    def op(pc,name,operands):
        return pc in ins and ins[pc][1]==name and args(pc)==operands
    def target(pc):
        m=re.search(r";\s*0x([0-9a-f]+)\s*<",ins[pc][2]);assert m
        return int(m[1],16)
    main,=[a for a,n in labels.items() if n=="main"]
    # The shared, same-image cold-start proof validates the CRT, optional
    # compiler frame, actual write values and the exclusive initializer path.
    assert main==int(boot["mainAddress"],16)
    cold_end=int(boot["peripheralInitEnd"],16)
    rows=direct_writes(dump,table_ranges)
    raw_rows=direct_writes(dump)
    # Account for every discarded direct-write lookalike; do not silently
    # omit a record outside a proven table range.
    table_rows=[r for r in raw_rows if r not in rows]
    assert all(any(a<=int(r["address"],16)<b for a,b in table_ranges) for r in table_rows)
    cold=[r for r in rows if main<=int(r["address"],16)<cold_end]
    assert [r["register"] for r in cold]==[
        "TIMSK0","TCCR0B","TCCR0A","TCNT0","OCR0B","TIFR0","TCCR0B","TIMSK0"],(board,cold)
    start,=[a for a,n in labels.items() if n.startswith("ExtrusionOutput::startTimer(")]
    start_end=min(a for a in labels if a>start)
    kinds=Counter()
    disarm_owners=Counter()
    reset_queries=[]

    def check_reset_query(pc,reg):
        # The extra read only tests OCIE0A. Both branches reach a fresh
        # mask load and preserve every other Timer0 interrupt enable.
        assert op(pc-22,"lds",(reg,"0x006e"))
        assert op(pc-18,"sbrs",(reg,"1"))
        assert ins[pc-16][1]=="rjmp" and target(pc-16)==pc-6
        assert op(pc-6,"lds",(reg,"0x006e"))
        assert op(pc-2,"andi",(reg,"0xfd"))
        assert op(pc,"sts",("0x006e",reg))

    def reset_query_controls(pc,reg):
        # Negative controls at the exact linked site, using a local
        # instruction-map mutation; no change to the original listing.
        for address,operand in ((pc-18,reg+", 0"),(pc-2,reg+", 0xfc")):
            old=ins[address]
            ins[address]=(old[0],old[1],operand)
            try:
                try:
                    check_reset_query(pc,reg)
                except AssertionError:
                    pass
                else:
                    raise RuntimeError(("reset mask mutation accepted",board,hex(address)))
            finally:
                ins[address]=old

    # The compiler may reuse a register loaded with 4 for Timer3 setup.
    # Check its last definition, and reject alternate entries into the
    # straight-line suffix from that definition through the SREG restore.
    previous={pc+width:pc for pc,(width,_,_) in ins.items()}
    def check_pwm_arm(clear):
        flag=args(clear)[1]
        mask=args(clear+2)[0]
        saved=args(clear-4)[0]
        assert op(clear-4,"in",(saved,"0x3f")) and ins[clear-2][1]=="cli"
        assert op(clear,"out",("0x15",flag)) and op(clear+2,"lds",(mask,"0x006e"))
        assert op(clear+6,"ori",(mask,"0x04")) and op(clear+8,"sts",("0x006e",mask))
        assert saved!=mask and op(clear+12,"out",("0x3f",saved))
        definition=previous[clear]
        while not op(definition,"ldi",(flag,"0x04")):
            mnemonic=ins[definition][1]
            if mnemonic=="sts":
                assert int(args(definition)[0],0)>=0x20  # no write to the AVR register file
            elif mnemonic not in ("cli","out"):
                assert mnemonic in ("ldi","lds","in","andi") and args(definition)[0]!=flag, (
                    board,hex(definition),"unproved PWM clear value")
            definition=previous[definition]
        return definition

    def no_alternate_entry(begin,end,entry_call=None,allowed_skip=None):
        def check(dest,source=None):
            if allowed_skip == (source,dest):
                return
            assert not begin<dest<=end,(board,hex(dest),"alternate Timer0 mask entry")
            if entry_call is not None and dest == begin:
                assert source == entry_call, (board, hex(begin), "unexpected terminal caller", source)
        for pc,(width,mnemonic,_) in ins.items():
            if mnemonic in ("jmp","rjmp","call","rcall") or mnemonic.startswith("br"):
                check(target(pc), pc)
            elif mnemonic in ("sbrc","sbrs","sbic","sbis","cpse") and pc+width in ins:
                check(pc+width+ins[pc+width][0], pc)
        for table in table_proof["tables"]:
            for dest in table["targets"]:
                check(int(dest,16))

    pwm_arm={}
    for row in rows:
        pc=int(row["address"],16);name=row["owner"];reg=row["operand"].lower();kind=row["register"]
        if row in cold:continue
        if kind=="TIFR0" and name=="main":
            assert not pwm_arm
            definition=check_pwm_arm(pc)
            no_alternate_entry(definition,pc+12)
            # A multi-bit W1C or an earlier SREG restore must not pass.
            for site,opcode,operand in ((definition,"ldi",reg+", 0x07"),(pc-2,"sei","")):
                old=ins[site]
                ins[site]=(old[0],opcode,operand)
                try:
                    try:
                        check_pwm_arm(pc)
                    except AssertionError:
                        pass
                    else:
                        raise RuntimeError(("PWM arm mutation accepted",board,hex(site)))
                finally:
                    ins[site]=old
            kinds["w1cCompareB"]+=1
            pwm_arm=dict(flagMaskDefinition=hex(definition),clear=hex(pc),enable=hex(pc+8),
                         restore=hex(pc+12),clearThroughRestoreCycles=7,negativeControls=2)
        elif kind=="OCR0B":
            assert name=="__vector_22" and op(pc-4,"in",(reg,"0x28"))
            assert op(pc-2,"subi",(reg,"0xc0")) and op(pc,"out",("0x28",reg))
            kinds["rearmPwm"]+=1
        elif kind=="TIFR0":
            assert name=="__vector_21" or name.startswith("ExtrusionOutput::startTimer(")
            assert op(pc-2,"ldi",(reg,"0x02"))
            kinds["w1cCompareA"]+=1
        elif kind=="TCCR0A":
            assert name=="main" and reg=="r1";kinds["normalMode"]+=1
        elif kind=="TCCR0B":
            assert name=="main" and op(pc-2,"ldi",(reg,"0x03"));kinds["sameClock"]+=1
        elif kind=="TIMSK0":
            if name.startswith("ExtrusionOutput::startTimer("):
                assert op(pc-2,"ori",(reg,"0x02"))
                # Follow the actual saved TIMSK0 argument through this image.
                assert re.fullmatch(r"r(?:1[6-9]|2[0-7])",reg)
                assert op(start,"mov",(reg,"r22"))
                for a in sorted(ins):
                    if not start<=a<start_end or a in (start,pc-2):continue
                    opcode=ins[a][1]
                    assert opcode not in ("call","rcall","icall","eicall","ijmp","eijmp","jmp")
                    operands=args(a)
                    writes_mask = operands[0] == reg or (opcode in ("movw","adiw","sbiw") and
                        int(operands[0][1:])+1 == int(reg[1:]))
                    assert not (writes_mask and
                        opcode not in ("cp","cpc","cpi","sbrc","sbrs","push","st","sts","out")),(board,hex(a),ins[a])
                kinds["armAdvance"]+=1
            elif re.fullmatch(r"\(anonymous namespace\)::cutMachineOutputsForReset\(\)(?: \[clone \.lto_priv\.\d+\])?", name):
                # All Timer0 interrupts end on the already-masked reset path.
                # The separate terminal CFG proof establishes there is no return
                # to normal operation. Verify the literal pair of timer masks here.
                assert reg == "r1" and op(pc-4, "sts", ("0x006f", "r1"))
                assert op(pc, "sts", ("0x006e", "r1"))
                entry, caller = terminal["machineLeaf"], terminal["machineCutCall"]
                assert pc == entry + 4 and ins[caller][1] == "call" and target(caller) == entry
                assert caller in terminal["requiredPrefix"]
                assert ins[previous[entry]][1] in ("ret", "jmp", "rjmp")
                no_alternate_entry(entry, pc, caller)
                kinds["terminalDisarmAll"] += 1
            else:
                assert op(pc-6,"lds",(reg,"0x006e"))
                if op(pc-2,"andi",(reg,"0xfd")):
                    reset=bool(re.fullmatch(r"ExtrusionOutput::resetClock\(\)(?: \[clone \.constprop\.\d+\])?",name))
                    assert reset or name in ("main","__vector_21")
                    disarm_owners["resetClock" if reset else name]+=1
                    # Out-of-line reset and the inlined terminal check
                    # have the same proven query/clear transaction.
                    if reset or op(pc-22,"lds",(reg,"0x006e")):
                        assert reset or name=="__vector_21"
                        check_reset_query(pc,reg)
                        reset_query_controls(pc,reg)
                        reset_queries.append(hex(pc-22))
                    kinds["disarmAdvance"]+=1
                elif op(pc-2,"ori",(reg,"0x04")):
                    assert name=="main";kinds["armPwm"]+=1
                else:
                    raise AssertionError((board, "unexpected Timer0 mask write", hex(pc)))
        else:raise AssertionError((board,row))
    assert kinds==Counter(w1cCompareA=3,w1cCompareB=1,rearmPwm=1,normalMode=2,sameClock=1,armAdvance=1,
                          disarmAdvance=4,armPwm=1,terminalDisarmAll=1),(board,kinds)
    assert disarm_owners==Counter(main=1,__vector_21=2,resetClock=1),(board,disarm_owners)
    assert len(reset_queries)==2,(board,reset_queries)
    sites=[]
    for pc,(_,opcode,arg) in ins.items():
        if opcode not in ("call","jmp","rcall","rjmp"):continue
        m=re.search(r";\s*0x([0-9a-f]+)\s*<",arg)
        if not m or int(m[1],16)!=start:continue
        if op(pc-6,"lds",("r22","0x006e")) and op(pc-2,"sbrs",("r22","1")):
            pass
        elif op(pc-8,"lds",("r22","0x006e")) and op(pc-4,"sbrc",("r22","1")):
            # ECMP extra pulse. A clear OCIE0A skips the first RJMP
            # and enters the CALL. Both exits rejoin the same earlier code.
            assert opcode=="call" and ins[pc][0]==4
            assert ins[pc-2][1]==ins[pc+4][1]=="rjmp"
            assert target(pc-2)==target(pc+4)<pc-8
            no_alternate_entry(pc-8,pc+4,allowed_skip=(pc-4,pc))
        else:
            assert op(pc-10,"lds",("r22","0x006e")) and op(pc-6,"sbrc",("r22","1"))
            assert ins[pc-4][1]=="rjmp" and target(pc-4)==pc+ins[pc][0]
            assert op(pc-2,"movw",("r24","r28"))
        sites.append(hex(pc))
    assert len(sites)==6,(board,sites)
    # No direct power reduction, prescaler reset/sync or clock scaling.
    for pc,(_,opcode,_) in ins.items():
        if opcode not in ("out","sts","sbi","cbi"):continue
        addr=int(args(pc)[0],0)+(0 if opcode=="sts" else 0x20)
        assert addr not in (0x43,0x61,0x64),(board,hex(pc),hex(addr))
    return dict(coldWrites=cold,pwmColdAdmission=pwm_arm,postStartKinds=dict(kinds),advanceMaskCallsites=sites,
                resetMaskQuerySites=reset_queries,disarmOwners=dict(disarm_owners),
                resetMaskNegativeControls=2*len(reset_queries),
                verifiedSwitchTables=table_proof["tables"],
                unprovedCrtHelperCalls=table_proof["unprovedCrtHelperCalls"],
                excludedTableWriteLookalikes=table_rows,
                switchTablePremises=["ABI-zero r1 at compares", "EIND=0 at helper",
                                     "no unmodeled indirect entry into guarded suffix"],
                directValuePatternsVerified=True,arbitraryIndirectAliasProof=False,
                atomicCallersRequired=True,pairedColdProofRequired=True)

def optional_bound(ledger, envelope, board):
    # No default zero for missing work. An arithmetic success is explicitly
    # conditional on the independent ownership and interval review.
    if ledger is None or envelope is None:
        return dict(conditionalAckUpperCycles=None,conditionalNoCoalescence=None,
                    unknown=["final same-image Task0032 window ledger",
                             "independently reviewed blocked interval envelope"])
    row=ledger["boards"][board];known=row["knownConditionalUpperCycles"]
    missing=[k for k in HIGH if k not in known or k in row["unknownDemand"]]
    e=envelope["boards"][board]
    if set(e)!=set(TERMS):
        missing+=["complete blocked interval envelope"]
    if missing:return dict(conditionalAckUpperCycles=None,conditionalNoCoalescence=None,unknown=missing)
    terms={k:known[k] for k in HIGH}
    terms.update(e)
    assert all(type(v) is int and v>=0 for v in terms.values())
    bound=sum(terms.values())
    return dict(conditionalAckUpperCycles=bound,conditionalNoCoalescence=bound<PERIOD,
                chargedCycles=terms,unknown=[])

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path);p.add_argument("sha256")
    p.add_argument("--ledger",type=Path);p.add_argument("--envelope",type=Path)
    a=p.parse_args()
    assert digest(a.archive.read_bytes())==a.sha256
    assert (a.ledger is None)==(a.envelope is None)
    ledger=json.loads(a.ledger.read_text()) if a.ledger else None
    envelope=json.loads(a.envelope.read_text()) if a.envelope else None
    with zipfile.ZipFile(a.archive) as z:
        assert z.testzip() is None
        s=json.loads(z.read("summary.json"));r=json.loads(z.read("a73-linked.json"))
        assert not s["failures"] and not r["archiveFailures"] and r["merge"]==s["sha"]
        assert set(s["targets"])==set(r["boards"])==set(BOARDS)
        if ledger:
            for doc in (ledger,envelope):
                assert doc["sha256"]==a.sha256 and doc["testedMerge"]==s["sha"]
                assert doc["windowCycles"]==PERIOD and set(doc["boards"])==set(BOARDS)
            # Review references pin an independently established envelope;
            # this script does not check the truth of that external proof.
            assert re.fullmatch(r"[0-9a-f]{64}",envelope["independentReviewSha256"])
        report=dict(testedMerge=s["sha"],sha256=a.sha256,overflowSpacingCycles=PERIOD,
                    boards={},releaseProof=False,
                    premises=["awake 16 MHz, Timer0 normal /64, continuous clock and correct peripheral domain",
                    "TOIE0 continuously enabled and TOV0 not cleared by software after initial arm",
                    "no other admitted IRQ or untracked indirect MMIO owner",
                    "higher-priority own-CPU counts include carry-in; lower-priority carry-in and all resume/mask intervals covered",
                    "post-RETI instruction may itself close I; charge full ensuing blackout, not just instruction length",
                    "terminal reset/off intervals excluded only with separate no-return proof",
                    "strict wrap-to-ack inequality, not average utilization; conditional arithmetic is not proof of premises"])
        build_checks=runpy.run_path(str(Path(__file__).with_name("task0039-compare-builds.py")))
        for board in BOARDS:
            b=r["boards"][board];t=s["targets"][board]
            assert b["hashes"]["build/Repetier.ino.elf"]==t["elf_sha256"]
            for name,h in b["hashes"].items():
                assert digest(z.read(board+"/"+name))==h,(board,name)
            irq=b["interrupts"];fg=b["foregroundMask"]
            pwm=irq["22"]["eventCostDiagnostic"]
            # Reuse the current Task0032 count premise as a *diagnostic*:
            # 7 PWM invocations including carry-in at one overflow window.
            n=PERIOD//4096+3
            assert pwm["candidateMinAverageSpacingInvocations"]=={
                "heaterFrame":128,"compensation":62,"adcPublication":32,"keyScan":2}
            counts={"heaterFrame":1,"compensation":1,"adcPublication":1,"keyScan":min(n,(n+1)//2+1)}
            pwm_charge=n*10+min(n*pwm["peakBodyCycles"],n*pwm["baseBodyCycles"]+
                           sum(counts[k]*pwm["eventSurchargeCycles"][k] for k in counts))
            listing=z.read(board+"/disassembly.txt").decode()
            decoded=verified_listing(board,listing)
            assert len(decoded[3]["tables"])==b["verifiedSwitchTables"],(board,"A73 switch count")
            boot=build_checks["board_image"](z,board,t,False)["boot"]
            report["boards"][board]=dict(
                elfSha256=t["elf_sha256"],directTimer0Writes=direct_writes(listing,decoded[2]),
                sourceTimer0Owners=audit_timer0_source(z,board),
                timer0DirectValueAudit=audit_direct_values(board,listing,boot,fg["terminalHeaterOffProof"],decoded),
                linkedOwnBodies={v:{"cycles":x["ownCpuBodyCycles"],"unresolved":x["unresolvedOwnCpuCycles"]}
                                 for v,x in irq.items()},
                foregroundHeaterMaskDiagnostic=fg["continuousForegroundHeaterResponseCycles"],
                foregroundUnresolvedMaskContexts=fg["unresolvedContexts"],
                conditionalPwmWindowDiagnostic=dict(invocations=n,ownCyclesWithEntry=pwm_charge,
                   note="Task0032 event count premise; not independently established for final image"),
                **optional_bound(ledger,envelope,board))
        print(json.dumps(report,indent=2))
if __name__=="__main__":main()
