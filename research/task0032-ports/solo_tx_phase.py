"""Timer0 phases at the selection of a TX interrupt inside an old Timer1.

Use after solo_m400_timing on the identical image. Arguments are a clean
1b16d032 checkout and Arduino #2995 ZIP. No observer needed for this pass.
Always use nominal clocks and the prior entry and event-class conditions.
"""
from functools import cache
from hashlib import sha256
import json
from pathlib import Path
import runpy
import subprocess
import sys
from unittest.mock import patch
from zipfile import ZipFile

import solo_m400_timing as m
import solo_returns
import solo_tx_edges
from solo_early import ORDERS
from solo_compare import BOARD, verify

PERIOD = 16384
FULL = (1 << PERIOD)-1
BASE = (262,90,2470)
LINKED = (250,84,2531)
LATCHED = (236,84,2531)
PASS = "53ab90b9a9eb193e21eae285c950a97c98887eeb301c1ef2fc9a1cc81706c1d2"


@cache
def visible(event, t):
    """Bit i represents first O flag i+1 clocks from TX selection.

    A B flag follows the preceding O by 64 clocks, then every 4096.
    Include equality. TX cannot have won with an older A, B or O pending.
    """
    assert 0 < t <= PERIOD
    if event == 4:
        return (1 << t)-1
    assert event == 2
    if t >= 4096:
        return FULL
    b = sum(((1 << t)-1) << j for j in range(0,PERIOD,4096))
    return ((b >> 64) | (b << (PERIOD-64))) & FULL


def dynamic(times, costs, earliest=(1,1,1), *, phase=False, first=False):
    """Try every subset of already served A, B, O at each pending RX.

    Admission is allowed when an upper time reaches a lower release time.
    No inference from a missing service. Always allow RX at the same slot,
    even if a competitor might have been pending. Never add idle time.
    """
    a, tx, end = costs
    waiting = [FULL] + [0]*7
    failed = 0
    reads = []
    for n in range(1 if first else 4):
        later = [0]*8
        latest = 0
        for used in range(8):
            possible = waiting[used]
            if not possible:
                continue
            elapsed = tx + times[used.bit_count()+n] + 86*n
            elapsed += a*bool(used&1) + 793*bool(used&2) + 87*bool(used&4)
            read = elapsed+33
            if read >= (n+2)*640 or elapsed+86 >= end:
                failed |= possible
                continue
            latest = max(latest,read)
            if not first and elapsed+86 >= (n+1)*640:
                later[used] = possible
            for i, event in enumerate((1,2,4)):
                if not used & event and elapsed >= earliest[i]:
                    permitted = visible(event,elapsed) if phase and i else FULL
                    waiting[used|event] |= possible & permitted
        if latest:
            reads.append(latest)
        if not any(later):
            break
        waiting = later
    else:
        for possible in later:
            failed |= possible
    return FULL ^ failed, reads


def failures(times, costs, *, first=False):
    """Independent enumeration. Record necessary release inequalities for
    each failing service order. A missing competitor gives no constraint.
    """
    a, tx, end = costs
    price = dict(A=a,B=793,O=87,R=86)
    result = set()
    for order in ORDERS:
        limits = dict(A=PERIOD,B=PERIOD,O=PERIOD)
        paid = tx
        n = 0
        for event, slot in zip(order,times,strict=True):
            latest = paid+slot
            if event == "R":
                n += 1
                if latest+33 >= (n+1)*640 or latest+86 >= end:
                    result.add(tuple(limits.values()))
                    break
                if first or latest+86 < n*640:
                    break
            else:
                limits[event] = latest
            paid += price[event]
        else:
            result.add(tuple(limits.values()))
    return result


@cache
def mask(b, o):
    # Independent one-based intervals, including a B in the 64 clocks
    # before the next O period begins.
    answer = 0
    for start in range(-64,PERIOD,4096):
        lo, hi = max(0,start), min(o,start+min(4096,b))
        if hi > lo:
            answer |= ((1 << (hi-lo))-1) << lo
    return answer


def allowed(boxes, earliest_a):
    bad = 0
    for a,b,o in boxes:
        if a >= earliest_a:
            bad |= mask(b,o)
    return FULL ^ bad


def classify(rows, costs, *, first=False):
    """Return all exclusions and a separate phase certificate per PC."""
    all_boxes = set()
    summary = [0,0,0]
    digest = sha256()
    by_pc = {}
    for p,t in sorted(rows.items()):
        boxes = failures(t,costs,first=first)
        by_pc[p] = boxes
        all_boxes.update(boxes)
        for earliest in (1,1218,1685):
            bits = allowed(boxes,earliest)
            check,_ = dynamic(t,costs,(earliest,1,1),phase=True,first=first)
            assert bits == check
            if earliest == 1:
                # Universal results also hold for independent A, B and O.
                independent,_ = dynamic(t,costs,first=first)
                assert (independent == FULL) == (bits == FULL)
                summary[0 if bits==FULL else 1 if bits else 2] += 1
                digest.update(p.to_bytes(4,"little"))
                digest.update(bits.to_bytes(PERIOD//8,"little"))
    print("TX_PHASE",costs,"first" if first else "chain",summary,digest.hexdigest(),
          "releaseProof=False",flush=True)
    return summary, all_boxes, by_pc


def guards(rows, boxes, *, first=False):
    # No phase relation required for the three common guards below.
    checks = [((1218,1218,1218),[1250])] if first else [
        ((1685,1685,1685),[1250,1625,1717]),
        ((1218,2204,2204),[1250,1893,1985,2236])]
    for cut, expected in checks:
        def fails(x):
            return any(a>=x[0] and b>=x[1] and o>=x[2] for a,b,o in boxes)
        assert not fails(cut)
        # Move just one release back by one clock at a time. These
        # are negative controls for the sufficient bounds, not losses.
        for i in range(3):
            lower = tuple(t-int(j==i) for j,t in enumerate(cut))
            assert fails(lower)
            witnesses = {p for p,t in rows.items() if not dynamic(t,BASE,lower,first=first)[0]}
            assert witnesses == {0x2d32c if cut[i]==1218 else 0xe7a8}
        maxima = [0]*4
        for p,t in rows.items():
            bits, reads = dynamic(t,BASE,cut,first=first)
            assert bits == FULL, (hex(p),cut)
            for i,read in enumerate(reads):
                maxima[i] = max(maxima[i],read)
        assert [x for x in maxima if x] == expected
        print("TX_GUARD",cut,expected,"releaseProof=False",flush=True)


def lease_bound(ins, irq):
    """Prove that a heater-expiry cut and the A pulse cannot coexist.

    Keep the raw path-class walk in solo_pair.linked intact. A cut
    followed by the skip at 0xd934 would require 1 == 0 in SRAM.
    Check both the instructions and the flow from ISR entry, treating
    the two CPSE inputs as unknown except for this local implication.
    """
    from pwm_sample_state import edge_cycles, SKIP, operands
    from rx_chain import ENTRY

    compa = 0x8688 + m.SHIFT
    cost, target = irq["cost"], irq["target"]
    assert compa == 0xd8cc
    m.solo_pair.linked(ins,cost,target,compa,m.OVERFLOW)

    def verify(pc, name, *args):
        width, op, arg = ins[pc]
        assert op == name and operands(arg) == args, hex(pc)
        return pc+width

    pc = compa
    while pc < 0xd8d4:
        size, op, arg = ins[pc]
        assert op in ("push","in")
        pc += size
    assert pc == 0xd8d4
    pc = verify(pc,"eor","r1","r1")
    while pc < 0xd8fc:
        size, op, arg = ins[pc]
        assert op in ("in","push","lds","and","andi") and operands(arg)[0]!="r1"
        pc += size
    assert pc == 0xd8fc and pc+ins[pc][0] == 0xd8fe
    assert verify(0xd8fe,"ldi","r24","0x01") == 0xd900
    pc = verify(0xd900,"sts","0x0809","r24")
    while pc < 0xd92c:
        size, op, arg = ins[pc]
        assert op in ("sts","lds","cbi")
        if op == "sts":
            addr = int(operands(arg)[0],0)
            assert (addr >= 0x200 or addr == 0x71) and addr != 0x809
        if op == "lds":
            assert operands(arg)[0] != "r1"
        pc += size
    assert pc == 0xd92c
    assert verify(pc,"cpse","r18","r1") == 0xd92e
    assert verify(0xd930,"lds","r18","0x0809") == 0xd934
    assert verify(0xd934,"cpse","r18","r1") == 0xd936
    for j in (0xd92e,0xd936):
        assert ins[j][:2] == (2,"rjmp") and target(ins[j][2]) == 0xd99e

    # Independent longest walk. Enumerate the unfiltered branch first.
    # Remember a cut only inside this one fully closed interrupt.
    @cache
    def path(pc, cut, refine, count=8):
        width, op, arg = ins[pc]
        nxt = pc+width
        if op == "reti":
            return cost(op)
        if pc == 0xd8fe:
            cut = True
        if cut and refine:
            assert pc != compa+0x178
        if op == "rjmp":
            children = (target(arg),)
        elif op.startswith("br"):
            children = (nxt,target(arg))
            if pc == compa+0x182:
                count -= 1
                assert count >= 0
                children = (children[count>0],)
        elif op in SKIP:
            children = (nxt,nxt+ins[nxt][0])
            if cut and refine and pc==0xd934:
                children = (nxt,)
        else:
            assert op not in ("jmp","ret","call","icall","rcall","ijmp","eijmp","sei")
            children = (nxt,)
        return max(edge_cycles(ins,cost,target,(pc,),(v,))+path(v,cut,refine,count)
                   for v in children)

    assert ENTRY+path(compa,False,False)==LINKED[0]==250
    assert ENTRY+path(compa,False,True)==LATCHED[0]==236
    print("TX_LEASE",LINKED[0],LATCHED[0],"releaseProof=False",flush=True)


def check_six(rows, by_pc):
    """First sufficient A bound allowing some B/O phase at each residual PC."""
    residual = {p:boxes for p,boxes in by_pc.items() if not allowed(boxes,1)}
    cuts = {0xe7a6:86,0xe7a8:1158,0xec24:86,0xec26:1180,0x2d328:87,0x2d32c:1212}
    assert residual.keys() == cuts.keys()
    for p,x in cuts.items():
        assert not allowed(residual[p],x-1)
        assert allowed(residual[p],x)
        for a in (x-1,x):
            assert dynamic(rows[p],LATCHED,(a,1,1),phase=True)[0] == allowed(residual[p],a)
    boxes = set().union(*by_pc.values())
    assert not allowed(boxes,1211)
    assert allowed(boxes,1212).bit_count() == 7636
    common = FULL
    for p,t in rows.items():
        phases,_ = dynamic(t,LATCHED,(1212,1,1),phase=True)
        assert phases == allowed(by_pc[p],1212)
        common &= phases
    assert common == allowed(boxes,1212)
    print("TX_SIX",[(hex(p),x) for p,x in cuts.items()],"releaseProof=False",flush=True)


def check(g, root, ins, irq, z, follow=None):
    q = json.loads(z.read("task0032/irq-cpu.json"))["boards"][BOARD]
    gate = irq["pending_advance_gate"](z,BOARD+"/",g,root,ins)
    assert gate == q["17"]["pendingAdvanceGate"]
    assert root[0] == 0xe5ba and irq["cost"]("reti") == 5
    # A full autonomous I=36 or full direction interval, no rearm or
    # stale residue. Check the sample lower bound on this image again.
    import advance_service as advance
    latency = m.joint_timer.intervals.sample_lower(z,BOARD,irq,ins,root,advance,4225)
    assert (advance.DIRECTION_DELAY,advance.PRESCALE,advance.CHUNK)==(40,64,254)
    assert latency+37*advance.PRESCALE+1 == 2470 == BASE[2]
    assert (2470-1218,2470-1685) == (1252,785)
    # All A paths, even the longer fault and long-interval arms.
    lease_bound(ins,irq)
    base,_ = solo_returns.resumes(g,ins,irq)
    passed = {p for p,t in base.items() if solo_returns.schedule(t,793,"tx")}
    assert len(base)==4070 and len(passed)==3710
    assert sha256(b"".join(p.to_bytes(4,"little") for p in sorted(passed))).hexdigest()==PASS
    new = solo_tx_edges.prefixes(g,ins,irq,base,gate)
    omitted = set(base)-passed-set(new)
    assert len(omitted)==13 and 0xe7ba in omitted
    rows = {p:t for p,t in new.items() if p not in passed}
    assert len(rows)==347 and max(t[0] for t in rows.values())==1127
    assert max(new[p][0] for p in new.keys() & passed) <= 14
    print("TX_EXCLUDED",sorted(map(hex,omitted)),flush=True)
    expected_counts = {
        (BASE,True): [70,255,22], (BASE,False): [0,325,22],
        (LINKED,True): [87,239,21], (LINKED,False): [30,296,21],
        (LATCHED,True): [145,196,6], (LATCHED,False): [88,253,6],
    }
    output = {}
    for costs in (BASE,LINKED,LATCHED):
        for first in (True,False):
            counts, boxes, by_pc = classify(rows,costs,first=first)
            assert counts == expected_counts[costs,first]
            output[costs,first] = by_pc
            if costs == BASE:
                guards(rows,boxes,first=first)
                expected = (11452,11452) if first else (7508,9584)
                for a,count in zip((1218,1685),expected,strict=True):
                    assert allowed(boxes,a).bit_count() == count
    check_six(rows,output[LATCHED,False])
    if follow is not None:
        follow(g, root, ins, irq, gate, new, passed)
    return output


def run(root, archive, *, follow=None):
    assert subprocess.check_output(["git","rev-parse","HEAD"],cwd=root,text=True).strip()==m.COMMIT
    assert not subprocess.check_output(["git","status","--porcelain","--","tools","Repetier"],cwd=root)
    verify(archive,m.ARCHIVE)
    with ZipFile(archive) as z:
        assert len(z.namelist()) == len(set(z.namelist()))
        info = json.loads(z.read("summary.json"))
        assert info["sha"] == m.COMMIT and not info["failures"]
        assert sha256(z.read(BOARD+"/build/Repetier.ino.elf")).hexdigest()==m.ELF
        assert sha256(z.read(BOARD+"/build/Repetier.ino.hex")).hexdigest()==m.HEX
        tools = root/"tools"
        m.linked(archive,z,tools)
        tx = json.loads(z.read("task0032/linked-transport.json"))["boards"][BOARD]["udre"]
        times = [c for path in tx for c in path["cycles"]]
        assert min(times)==61 and max(times)==84 and 61+2470==LINKED[2]
        q = json.loads(z.read("task0032/irq-cpu.json"))
        assert q["testedMerge"]==m.COMMIT
        for v in ("21","22","23","25","26"):
            assert q["boards"][BOARD][v]["interruptOpenSites"] == 0
        sys.path[:0] = [str(tools/"task0034"),str(tools/"task0032")]
        irq = runpy.run_path(str(tools/"task0034/irq-mask-cfg.py"))
        original = irq["timer1_exclusion"]
        reports = []

        def observe(g,entry,ins):
            result = original(g,entry,ins)
            assert result == q["boards"][BOARD]["17"]["selfMask"]
            reports.append(check(g,entry,ins,irq,z,follow))
            return result

        with patch.dict(irq["inventory"].__globals__,timer1_exclusion=observe):
            irq["inventory"](z,BOARD,constant_pwm=True)
        report, = reports
    print("TX_DONE",BOARD,m.COMMIT,"releaseProof=False")
    return report


if __name__ == "__main__":
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
