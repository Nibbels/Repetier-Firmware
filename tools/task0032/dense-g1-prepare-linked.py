#!/usr/bin/env python3
"""Actual linked G1 preparation cost, controlled occupancy (no IRQ/serial execution).

Reuse the existing qualified AVR interpreter and warm initialization. Each
published slot is created by the real decoded G1 dispatch, never by writing
a synthetic prepared profile. Start from an explicitly empty warm queue;
no slot retires during the measured fill. This is a finite own-CPU
diagnostic, not a wire throughput, physical pulse or global timing proof.
"""
import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import struct
import tempfile
import zipfile

import printline_layout as pl
from advance_chain_linked import prepare_chain, OUTPUT
from foreground_fixture import prepare_image, required_layout
from command_foreground import required_layout as command_layout
from planner_foreground import initialize_planner, required_layout as planner_layout
from planner_foreground import floats, tx_state
from peripheral_fixture import ram_symbol

TESTED = "d15be417fe098cf3af739abcb4bed963478029b9"
ZIP_SHA = "26a4df1a39555fae2d8cef5e16a38233d3dc64874c396a88e3060f16a09cece7"
ARTIFACT = 15991670595
BOARDS = ("RF1000", "RF2000", "RF2000v2", "RF2000-X44")
TOKENS = ("PrintLine::prepareQueueMove(", "MotionPlanner::prepareCheckedMove(",
          "MotionPlanner::updateLookahead(", "ExtrusionPlanner::prepareSteps(",
          "gcodeExtrusionCalibrated(", "MotionNumericDomain::limitProfileSpeed(",
          "MotionNumericDomain::quantizedProfileRate(")
PARAMS = 0x1000 | 128 | 1 | 4 | 8 | 16 | 64 | 256

def f32(v):
    return struct.unpack("<f", struct.pack("<f", v))[0]

def rounded(v):
    return math.floor(v + 0.5) if v >= 0 else math.ceil(v - 0.5)

def frame(line, x, y, e, f):
    payload = struct.pack("<HHHHffff", PARAMS, 0, line, 1, x, y, e, f)
    a = b = 0
    for byte in payload:
        a = (a + byte) % 255
        b = (b + a) % 255
    return payload + bytes((a, b))

def calls(timeline, img):
    # A returned call is timed by its own entry and the first boundary
    # after its call depth drops. No summing nested inclusive bodies.
    tokens = {}
    for token in TOKENS:
        names = [name for name, pc in img.symbols.items()
                 if pc < 0x40000 and img.sizes[name] and token in name and "::__c" not in name]
        assert len(names) <= 1, (img.board, token, names)
        if names:
            tokens[img.symbols[names[0]]] = token
    assert TOKENS[0] in tokens.values() and TOKENS[1] in tokens.values()
    active, rows = [], []
    for t, pc, i, mask, stack, depth in timeline:
        while active and depth < active[-1]["depth"]:
            row = active.pop()
            row["end"] = t
            row["cycles"] = t - row["start"]
            assert row["cycles"] > 0
            rows.append(row)
        if pc in tokens:
            active.append(dict(kind=tokens[pc], start=t, depth=depth))
    assert not active, active
    return sorted(rows, key=lambda x:x["start"])

def seed(mod, img):
    seeded = prepare_image(mod, img)
    interval = 40 if img.board == "RF2000v2" else 36
    c, base, q = prepare_chain(mod, seeded, ((144,144,1,1310),)*2,
                               5000,1000,0,True,interval)
    # The common seed supplies calibrated warm collaborators and GPIO.
    # This separate experiment declares an empty, stationary queue at
    # the existing 1000/1000/1000 physical position. No fake live retire.
    assert c.get(q,2) == 0
    c.mem[base:base+pl.QUEUE_SIZE] = bytes(pl.QUEUE_SIZE)
    c.symput("StepExecutor::queuedRate",0,2)
    initial = initialize_planner(c,mod,prefix_x_steps=0,prefix_e_steps=0,append_e_steps=4)
    c.symput(OUTPUT,1,1,4)  # declared unexpired relax countdown, no cold warmups
    assert c.symget("Printer::gcodeModes",2) == 0
    assert floats(c,"Printer::moveTarget",11)[8:11] == [0.,0.,0.]
    assert c.symget("Printer::xyMotion",4,0,signed=True) == 1000
    assert c.symget("Printer::xyMotion",4,4,signed=True) == 1000
    assert c.symget("Printer::zMotion",4,0,signed=True) == 1000
    return c,base,q,initial

def measure(mod,img,name,delta):
    c,base,q,initial = seed(mod,img)
    scale = initial["stepsPerMm"]
    slot_bytes = lambda index: bytes(c.mem[base+index*pl.SLOT_SIZE:base+(index+1)*pl.SLOT_SIZE])
    # The actual GCode object uses the checked DWARF field layout.
    command = img.addr(ram_symbol(img,"commandQueue"))
    assert img.sizes[ram_symbol(img,"commandQueue")] == 175
    # The identically prefixed flash-string labels are not callable code.
    entry = img.symbols["Commands::executeGCode(GCode*)"]
    assert img.sizes["Commands::executeGCode(GCode*)"] > 0 and entry in img.code
    old_steps = [1000,1000,1000]
    prev_e = remainder = 0.
    total_e = 0
    rows = []
    for n in range(1,97):
        occupancy = c.get(q+4)
        if occupancy == 24:
            break
        assert c.get(q,2)==0 and c.get(q+2)==0 and c.get(q+3)==occupancy
        prior = [slot_bytes(i) for i in range(occupancy)]
        x,y,e = (f32((origin+n*d)/s) for origin,d,s in zip((1000,1000,0),delta,
                                                           (scale[0],scale[1],scale[3])))
        targets = [rounded(f32(x*scale[0])),rounded(f32(y*scale[1])),1000]
        requested = f32(f32(e-prev_e)*scale[3])
        e_steps = rounded(requested)
        remainder = f32(f32(requested-e_steps)+remainder)
        if remainder >= .5:
            e_steps += 1
            remainder = f32(remainder-1.)
        elif remainder < -.5:
            e_steps -= 1
            remainder = f32(remainder+1.)
        expected = [v-w for v,w in zip(targets,old_steps)]+[e_steps]
        assert all(v>=0 for v in expected) and -.5 <= remainder < .5
        moving = any(expected)
        c.mem[command:command+86] = bytes(86)
        c.put(command,PARAMS,2);c.put(command+4,n,2);c.put(command+8,1,2)
        for offset,value in ((10,x),(14,y),(22,e),(26,1200.)):
            c.mem[command+offset:command+offset+4]=struct.pack("<f",value)
        before_tx=tx_state(c)
        c.cy=0;c.timeline=[];c.calls=[];c.edges=[];c.minsp=c.sp;c.sreg=128
        c.setpair(24,command)
        c.run(entry,limit=300000)
        assert c.sp==0x21ff and not c.return_stack and c.r[1]==0 and c.flag(7)
        assert tx_state(c)==before_tx, (img.board,name,n,"unexpected error/report")
        assert not c.edges and c.symget(OUTPUT,2,signed=True)==0
        assert c.symget(OUTPUT,2,2,signed=True)==0
        assert [c.symget("Printer::cartesianPlanner",4,4*i,signed=True) for i in range(3)]==targets
        assert floats(c,"Printer::extrusionPlanner",3)==[e,0.,remainder]
        assert floats(c,"Printer::moveTarget",4)[:2]==[x,y]
        assert floats(c,"Printer::moveTarget",4)[3]==e
        assert c.get(q+4)==occupancy+int(moving), (img.board,name,n,expected,c.get(q+4))
        assert c.get(q+3)==(occupancy+int(moving))%24
        for i,b in enumerate(prior):
            if moving and occupancy>=3 and i==occupancy-1:
                continue  # actual planner may revise only the immediate prior tail
            assert slot_bytes(i)==b,(img.board,name,n,"unexpected old slot mutation",i)
        profile = None
        if moving:
            a = base+occupancy*pl.SLOT_SIZE
            assert [c.get(a+4+4*i,4,signed=True) for i in range(4)]==expected
            assert c.get(a+pl.REMAINING,4)==max(expected)
            assert c.get(a)&1 and not (c.get(a+1)&128)
            rates = [c.get(a+k,2) for k in (pl.V_MAX,pl.V_START,pl.V_END)]
            assert 0<rates[0] and max(rates[1:])<=rates[0]
            profile = dict(delta=expected,remaining=max(expected),maximumRate=rates[0],
                           entryRate=rates[1],exitRate=rates[2],leadGain=c.get(a+pl.ADVANCE,2))
        costs=calls(c.timeline,img)
        parent,=[v for v in costs if v["kind"]==TOKENS[0]]
        check=[v for v in costs if v["kind"]==TOKENS[1]]
        look=[v for v in costs if v["kind"]==TOKENS[2]]
        assert len(check)==int(moving) and len(look)<=int(moving)
        if moving:
            assert parent["start"]<=check[0]["start"]<check[0]["end"]<=parent["end"]
        if look:
            assert check[0]["end"]<=look[0]["start"]<look[0]["end"]<=parent["end"]
        # Retain exact, DWARF-validated input bytes to each real junction.
        # The next slot was previously unpublished; limitJunction changes only
        # its entry rate and its predecessor's exit rate. Neither affects its
        # own calculation. Use the actual before/after predecessor snapshots.
        limits=[v for v in costs if v["kind"]==TOKENS[5]]
        assert len(limits) in (0,2)
        junction=None
        if limits:
            assert moving and occupancy>=3 and len(look)==1
            assert look[0]["start"]<limits[0]["start"]<limits[0]["end"]<=limits[1]["start"]<limits[1]["end"]<look[0]["end"]
            settings=struct.pack("<7f",*initial["mmPerStep"],
                *initial["effectiveJerks"],struct.unpack("<f",struct.pack("<I",c.symget("Extruder::motionJerk_",4)))[0])
            assert len(settings)==28
            junction=dict(previousHex=prior[-1].hex(),nextHex=slot_bytes(occupancy).hex(),
                settingsHex=settings.hex(),expectedRates=[c.get(base+(occupancy-1)*pl.SLOT_SIZE+pl.V_END,2),profile["entryRate"]],
                restLimitCycles=sum(v["cycles"] for v in limits))
        frame_bytes=frame(n,x,y,e,1200.)
        rows.append(dict(line=n,occupancy=occupancy,moving=moving,expectedDelta=expected,
                         binaryV2Hex=frame_bytes.hex(),bytes=len(frame_bytes),
                         dispatchOwnCycles=c.cy,stackBytes=0x21ff-c.minsp,
                         prepareOwnCycles=parent["cycles"],checkedMoveCycles=sum(v["cycles"] for v in check),
                         lookaheadCycles=sum(v["cycles"] for v in look),
                         calls=costs,profile=profile,junction=junction,nominalERemainder=remainder,
                         targetBudgetCycles=len(frame_bytes)*800))
        old_steps=targets;prev_e=e;total_e+=e_steps
    assert c.get(q+4)==24 and set(v["occupancy"] for v in rows)==set(range(24))
    assert sum(v["moving"] for v in rows)==24
    assert sum(v["expectedDelta"][3] for v in rows)==total_e
    if name=="substep":
        assert any(not v["moving"] for v in rows), "missing zero-step control"
    print(img.board,name,len(rows),"commands,",sum(not v["moving"] for v in rows),
          "zero-step; dispatch cycles",min(v["dispatchOwnCycles"] for v in rows),
          max(v["dispatchOwnCycles"] for v in rows),flush=True)
    return dict(initial=initial,rows=rows,finalXYZ=old_steps,nominalETotal=total_e,
                finalRemainder=remainder,queueCount=c.get(q+4),releaseProof=False)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive",required=True,type=Path)
    parser.add_argument("--out",required=True,type=Path)
    args=parser.parse_args()
    args.out.unlink(missing_ok=True)
    with args.archive.open("rb") as f:
        assert hashlib.file_digest(f,"sha256").hexdigest()==ZIP_SHA
    with tempfile.TemporaryDirectory() as d:
        root=Path(d)/"evidence"
        with zipfile.ZipFile(args.archive) as z:
            names=[n for n in z.namelist() if n=="summary.json" or
                   any(n.startswith(b+"/build/sketch/") or n in
                       (b+"/symbols.txt",b+"/disassembly.txt",b+"/build/Repetier.ino.elf",
                        b+"/build/Repetier.ino.hex") for b in BOARDS)]
            z.extractall(root,names)
        summary=json.loads((root/"summary.json").read_text())
        assert summary["sha"]==TESTED and not summary["failures"]
        spec=importlib.util.spec_from_file_location("debt",Path(__file__).with_name("advance-debt-linked.py"))
        debt=importlib.util.module_from_spec(spec);spec.loader.exec_module(debt)
        el=debt.load_energy()
        archive=Path(d)/"repacked.zip"
        sha,meta=el.sl.evidence(root,archive)
        assert sha==TESTED
        mod=el.load_interpreter(root)
        result=dict(scope=__doc__,testedMerge=TESTED,artifact=ARTIFACT,archiveSha256=ZIP_SHA,
                    boards={},releaseProof=False)
        for board in BOARDS:
            layout={**required_layout(board),**command_layout(),**planner_layout()}
            size,fields=layout["GCode"]
            layout["GCode"]=(size,{**fields,"Y":14,"F":26})
            el.original_layout(root/board/"build/Repetier.ino.elf",layout)
            img=mod.Image(archive,board)
            result["boards"][board]=dict(elfSha256=meta[board]["elf_sha256"],
                dense=measure(mod,img,"eight-step", (8.,6.,2.)),
                substep=measure(mod,img,"substep", (.625,.375,.125)))
        args.out.write_text(json.dumps(result,indent=2)+"\n")

if __name__=="__main__":
    main()
