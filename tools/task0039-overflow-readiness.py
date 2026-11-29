#!/usr/bin/env python3
"""Pin Timer0 admission inputs; do NOT mistake a demand ledger for a response proof.

Inspect the exact canonical archive. Optional future same-image Task0032
16384-cycle ledger and independently reviewed blocked-interval envelope
enable a conditional sufficient arithmetic check. No scheduler changes.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import zipfile

BOARDS=("RF1000","RF2000","RF2000v2","RF2000-X44")
PERIOD=16384
REGS={0x35:"TIFR0",0x44:"TCCR0A",0x45:"TCCR0B",0x46:"TCNT0",0x6e:"TIMSK0"}
HIGH=("motionTimer1","advance","pwm")
# Each independent input is a bound on union of the named own-CPU intervals
# in any 16384-cycle window after a wrap, including boundary overlap.
TERMS=("initialMaskOrLowerPriorityCarryIn","flagVisibilityAndFinalSelection",
       "postRetiSeiAndOtherResumedAdmissionGaps","selectiveMaskOrOtherExclusions")

def digest(data):
    return hashlib.sha256(data).hexdigest()

def direct_writes(dump):
    # Direct-address discovery only. Do not claim absence of indirect MMIO
    # stores, aliasing, or proof of a register value from this listing.
    owner=None;rows=[]
    for line in dump.splitlines():
        m=re.match(r"^([0-9a-f]+) <(.*)>:$",line)
        if m:owner=m[2];continue
        m=re.match(r"^\s*([0-9a-f]+):\t(?:[0-9a-f]{2} )+\s*\t(out|sts|sbi|cbi)\s+0x([0-9a-fA-F]+),\s*(.*?)$",line)
        if not m:continue
        pc,op,address,operand=m.groups()
        addr=int(address,16)+(0 if op=="sts" else 0x20)
        if addr in REGS:
            rows.append(dict(address=hex(int(pc,16)),register=REGS[addr],owner=owner,
                             instruction=op,operand=operand.split(";")[0].strip()))
    return rows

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
            report["boards"][board]=dict(
                elfSha256=t["elf_sha256"],directTimer0Writes=direct_writes(z.read(board+"/disassembly.txt").decode()),
                linkedOwnBodies={v:{"cycles":x["ownCpuBodyCycles"],"unresolved":x["unresolvedOwnCpuCycles"]}
                                 for v,x in irq.items()},
                foregroundHeaterMaskDiagnostic=fg["continuousForegroundHeaterResponseCycles"],
                foregroundUnresolvedMaskContexts=fg["unresolvedContexts"],
                conditionalPwmWindowDiagnostic=dict(invocations=n,ownCyclesWithEntry=pwm_charge,
                   note="Task0032 event count premise; not independently established for final image"),
                **optional_bound(ledger,envelope,board))
        print(json.dumps(report,indent=2))
if __name__=="__main__":main()
