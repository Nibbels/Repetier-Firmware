#!/usr/bin/env python3
"""Measure isolated real AVR direct-energy Timer1 calls and STEP spacings.

Not a concurrent peripheral simulation or a mechanical/thermal release gate.
Unmet spacing or CPU budget is reported as evidence against selection.
"""
import printline_layout as pl
import argparse
import importlib.util
import json
import math
from pathlib import Path
import re
import subprocess
import tempfile

HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("stop_linked",HERE/"current-stop-tail-linked.py")
sl=importlib.util.module_from_spec(spec);spec.loader.exec_module(sl)

FAST_PROFILE=False
COMPACT=False
Z_DIR_OWNER=False
QUEUE_ENERGY=False

def load_interpreter(evidence):
    """Use the actual archived ECMP representation, not historical float bits."""
    mod=sl.lt.load_interpreter()
    original=mod.setup
    q23={}
    deposition_only={}
    mod.direct_rise={}
    for board in sl.lt.BOARDS:
        h=(evidence/board/'build/sketch/ExtrusionCompensation.h').read_text()
        integer='using Units = int32_t;' in h and 'unitsPerStep = INT32_C(8388608)' in h
        floating='volatile float ratio_' in h
        assert integer != floating,(board,'unknown ECMP representation')
        q23[board]=integer
        deposition_only[board]='bool addDepositionStep()' in h
        assert not deposition_only[board] or integer
        limits=evidence/board/'build/sketch/PreparedDirectProfile.h'
        mod.direct_rise[board]=limits.is_file() and "uint32_t rise;" in limits.read_text()
    # The current executor charges only forward XY deposition. Archived
    # candidates used both signs, including stationary E movements.
    def ecmp_sign(board,sign,xy=True):
        assert sign in (-1,1)
        return int(sign>0 and xy) if deposition_only[board] else sign
    mod.ecmp_sign=ecmp_sign
    def setup(img,**kw):
        c,pc,move,errors,o=original(img,**kw)
        if q23[img.board]:
            assert img.sizes['Printer::extrusionCompensation']==8
            ratio=kw['ratio'];units=round(ratio*(1<<23))
            assert 0<=units<=1<<23 and units/(1<<23)==ratio
            c.symput('Printer::extrusionCompensation',units,4)
        # Translate the pinned old two-owner seed after ELF layout checks.
        if img.sizes["StepExecutor::stepClocks"]==22:
            assert kw["owner"] in (0,1)
            base=img.addr("StepExecutor::stepClocks")
            prior=bytes(c.mem[base:base+20])
            c.mem[base:base+22]=prior[:10]+b"\x00"+prior[10:]+b"\x00"
        # A warm cruise owner has already published the exact *legacy*
        # reciprocal, not 16 MHz/rate (above 8192 the original interval
        # was interpolated). Seed coherent state before testing cache reuse.
        if kw.get("owner") == 1 and kw.get("phase") == "cruise" and "StepExecutor::queuedRate" in img.sizes:
            rate=kw["rate"]
            assert 0<rate<=65535
            if rate<512:
                period=16000000//max(rate,1)
            else:
                width=32 if rate<8192 else 4096
                base=rate//width*width
                upper=16000000//base
                lower=16000000//(base+width)
                period=upper-(upper-lower)*(rate%width)//width
            c.symput("StepExecutor::queuedRate",rate,2)
            c.symput("StepExecutor::stepIntervalTicks",max(512,period),4)
        return c,pc,move,errors,o
    mod.setup=setup
    return mod


def checked_layout(elf):
    # The old validator returns its own mutable member dictionary. Never
    # rename a key through that alias (it poisoned the next board in #229).
    # Independently validate the anonymous union's referenced DIE and both
    # alternatives; do not accept an unrelated type named Limits.
    import copy
    raw=subprocess.check_output(["readelf","--debug-dump=info",str(elf)],text=True)
    has_cadence=bool(re.search(r"DW_AT_name\s*:.*\bPreparedCadence\s*$",raw,re.M))
    # Select the new union only from the actual archived production headers,
    # not from a missing DWARF type alone. Unknown layouts still fail closed.
    motion=elf.parent/'sketch/Motion.h'
    executor=elf.parent/'sketch/StepExecutor.cpp'
    unified_energy=False
    if motion.is_file() and executor.is_file():
        source=motion.read_text()
        if 'GuardedRamp' not in source:
            assert COMPACT and FAST_PROFILE
            assert 'LookaheadData lookahead;' in source
            assert 'PreparedDirectProfile::Limits directProfile;' in source
            body=executor.read_text()
            assert 'nextStepSpeed(' not in body and 'RampArithmetic::' not in body
            assert 'uint32_t StepExecutor::armDirectStep(PrintLine& move)' in body
            assert 'const uint32_t interval = direct.directProfile.plateauTicks;' in body
            unified_energy=True
    saved=sl.LAYOUT
    try:
        sl.LAYOUT=copy.deepcopy(saved)
        fields=sl.LAYOUT["PrintLine"][1]
        assert fields.pop("lookahead")==28
        fields[None]=28
        if COMPACT:
            sl.LAYOUT["PrintLine"]=pl.PRINT_LINE
            sl.LAYOUT["StepProfile"]=pl.STEP_PROFILE
            if not unified_energy:
                sl.LAYOUT["GuardedRamp"]=(8,{"accelSteps":0,"decelSteps":4})
            assert not has_cadence, "retired cadence storage reappeared"
        if re.search(r"DW_AT_name\s*:.*\bepochs\s*$",raw,re.M):
            sl.LAYOUT["StepClock"]=(11,{"ticks":0,"steps":4,"peak":8,"epochs":10})
        if has_cadence:
            sl.LAYOUT["StepProfile"][1]["cadence"]=20
            sl.LAYOUT["PreparedCadence"]=(2,{"physical":0,"groups":1})
            if re.search(r"DW_AT_name\s*:.*\bCadenceCursor\s*$",raw,re.M):
                sl.LAYOUT["CadenceCursor"]=(4,{"small":0,"smallLeft":1,"largeLeft":2,"completed":3})
        if re.search(r"DW_AT_name\s*:.*\bcooldownRemaining_\s*$",raw,re.M):
            sl.LAYOUT["ExtrusionOutput"]=(17,{"pendingSteps_":0,"leadSteps_":2,
                "relaxTicks_":4,"stepInterval_":5,"cooldownRemaining_":9,
                "direction_":13,"draining_":14,"advanceEnabled_":15,"inhibitMask_":16})
        if re.search(r"DW_AT_name\s*:.*\bcompensationEnabled_\s*$",raw,re.M):
            # Preserve the pinned fixture offsets; validate the new owner byte too.
            fields=dict(sl.LAYOUT["ZMotion"][1])
            fields["compensationEnabled_"]=42
            sl.LAYOUT["ZMotion"]=(43,fields)
        if QUEUE_ENERGY:
            # CU-050 changes only the four configured offsets, not the
            # pause-phase or executed-return ledger used by these replays.
            # Select from the archived header and still verify actual DWARF
            # on every complete type; preserve pinned historical step images.
            pause_source=(elf.parent/"sketch/PrintPause.h").read_text()
            physical_mm="float parkMm_[4]" in pause_source
            legacy_steps="int32_t parkSteps_[4]" in pause_source
            assert physical_mm != legacy_steps, "unknown pause parking representation"
            pause_fields={"phase_":0,"pauseSinceSenseSample_":1,"parked_":2,
                "servicingMotion_":3,"standbyAt_":4,
                ("parkMm_" if physical_mm else "parkSteps_"):8,
                "returnPosition_":24,"extruderReturnSteps_":36}
            pause_size=40
            if re.search(r"DW_AT_name\s*:.*\breturnBeforeJog_\s*$",raw,re.M):
                pause_fields["returnBeforeJog_"]=40
                pause_size=44
            # CU-069 adds a cold-completion display accumulator, the signed
            # initial E debt and one observer flag. Preserve the old replay
            # inputs and verify the selected concrete layout against DWARF.
            if "uint32_t manualTravelSteps_" in pause_source:
                assert physical_mm and pause_size == 44
                assert "int16_t manualPendingBefore_" in pause_source
                assert "volatile bool manualTravelActive_" in pause_source
                pause_fields.update({"manualTravelSteps_":44,"manualPendingBefore_":48,
                                     "manualTravelActive_":50})
                pause_size = 51
            # CU-046/057 add one restore-state byte per fitted hotend.
            # Select the reviewed representation from the staged header and
            # independent board profile; still validate every complete DWARF body.
            if "uint8_t temperatureRestore_[NUM_EXTRUDER]" in pause_source:
                assert physical_mm and pause_size in (44,51)
                board = elf.parent.parent.name
                assert board in sl.lt.BOARDS
                pause_fields["temperatureRestore_"]=pause_size
                pause_size += 2 if board in ("RF2000", "RF2000v2") else 1
            if "pauseSinceSenseSample_" not in pause_source:
                # The installed fresh owner carries the sticky interruption
                # itself. This is the one reviewed replacement layout, not
                # permission to infer arbitrary offsets from candidate DWARF.
                assert physical_mm and pause_size in (52,53)
                assert "int32_t returnBeforeJog_" in pause_source
                assert "uint32_t manualTravelSteps_" in pause_source
                assert "int16_t manualPendingBefore_" in pause_source
                assert "volatile bool manualTravelActive_" in pause_source
                assert "uint8_t temperatureRestore_[NUM_EXTRUDER]" in pause_source
                sense_source=(elf.parent/"sketch/SenseOffsetControl.h").read_text()
                assert "void revokeObservationLocked()" in sense_source
                assert "volatile Observation observation_" in sense_source
                pause_size=51 if board in ("RF1000","RF2000-X44") else 52
                pause_fields={"phase_":0,"parked_":1,"servicingMotion_":2,
                    "standbyAt_":3,"parkMm_":7,"returnPosition_":23,
                    "extruderReturnSteps_":35,"returnBeforeJog_":39,
                    "manualTravelSteps_":43,"manualPendingBefore_":47,
                    "manualTravelActive_":49,"temperatureRestore_":50}
            sl.LAYOUT["PrintPause"]=(pause_size,pause_fields)
            sl.LAYOUT["DigitCompensation"]=(23,{"intervalScale_":21})
            # The multi-segment replay seeds the actual ring layout.
            sl.LAYOUT["MoveQueue"]=pl.MOVE_QUEUE
        layout=copy.deepcopy(original_layout(elf))
    finally:
        sl.LAYOUT=saved
    pattern=re.compile(r"^\s*<(\d+)><([0-9a-f]+)>: Abbrev Number: \d+(?: \((DW_TAG_\w+)\))?",re.M)
    blocks=list(pattern.finditer(raw))
    nodes={};stack=[]
    for i,b in enumerate(blocks):
        depth=int(b[1]);stack=stack[:depth]
        if b[3] is None:continue
        body=raw[b.end():blocks[i+1].start() if i+1<len(blocks) else len(raw)]
        attrs=dict(re.findall(r"DW_AT_(\w+)\s*:\s*([^\n]+)",body))
        node={"tag":b[3],"attrs":attrs,"children":[]}
        offset=int(b[2],16);nodes[offset]=node
        if stack:stack[-1]["children"].append(node)
        stack.append(node)
    def name(n):
        return n["attrs"].get("name","").rsplit(": ",1)[-1]
    def target(n):
        return nodes[int(re.fullmatch(r"<0x([0-9a-f]+)>",n["attrs"]["type"])[1],16)]
    def size(n):
        return int(n["attrs"]["byte_size"],0)
    def location(n):
        v=n["attrs"]["data_member_location"]
        m=re.search(r"DW_OP_plus_uconst: (\d+)",v)
        assert m or v.isdecimal(),v
        return int(m[1] if m else v)
    expected={"ceiling":0,"exitEnergy":4,"drop":8,"horizon":12,"valid":16}
    if FAST_PROFILE:expected["plateauTicks"]=17
    limit_size=21 if FAST_PROFILE else 17
    header=elf.parent/'sketch/PreparedDirectProfile.h'
    if header.is_file() and "uint32_t rise;" in header.read_text():
        assert FAST_PROFILE
        expected["rise"]=21
        limit_size=25
    if COMPACT or has_cadence:
        profiles=0
        for n in nodes.values():
            if n["tag"]!="DW_TAG_structure_type" or name(n)!="StepProfile" or "byte_size" not in n["attrs"]:continue
            members={name(c):c for c in n["children"] if c["tag"]=="DW_TAG_member" and "data_member_location" in c["attrs"]}
            if not members:continue
            gain=target(members["advanceL"])
            while gain["tag"] in ("DW_TAG_typedef","DW_TAG_const_type","DW_TAG_volatile_type"):
                gain=target(gain)
            assert size(gain)==2
            if COMPACT:
                assert "cadence" not in members and size(n)==pl.STEP_PROFILE[0]
                assert set(members)==set(pl.PROFILE_MEMBERS)
            else:
                assert name(target(members["cadence"]))=="PreparedCadence"
            profiles+=1
        assert profiles
    matches=0
    for n in nodes.values():
        if n["tag"]!="DW_TAG_structure_type" or name(n)!="PrintLine" or "byte_size" not in n["attrs"]:continue
        members=[c for c in n["children"] if c["tag"]=="DW_TAG_member" and "data_member_location" in c["attrs"]]
        if not members:continue
        assert size(n)==(pl.SLOT_SIZE if COMPACT else 103)
        anonymous=[c for c in members if not name(c)]
        assert len(anonymous)==1 and location(anonymous[0])==(24 if COMPACT else 28)
        union=target(anonymous[0])
        assert union["tag"]=="DW_TAG_union_type" and size(union)==(pl.LOOKAHEAD[0] if COMPACT else 48)
        alternatives={name(c):c for c in union["children"] if c["tag"]=="DW_TAG_member"}
        expected_alternatives={"lookahead","directProfile"}
        if COMPACT and not unified_energy:
            expected_alternatives.add("guardedRamp")
            ramp=target(alternatives["guardedRamp"])
            assert name(ramp)=="GuardedRamp" and size(ramp)==8
        assert set(alternatives)==expected_alternatives
        for c in alternatives.values():
            assert "data_member_location" not in c["attrs"] or location(c)==0
        lookahead=target(alternatives["lookahead"])
        limits=target(alternatives["directProfile"])
        assert name(lookahead)=="LookaheadData" and size(lookahead)==(pl.LOOKAHEAD[0] if COMPACT else 48)
        if COMPACT:
            la={name(c):location(c) for c in lookahead["children"] if c["tag"]=="DW_TAG_member" and "data_member_location" in c["attrs"]}
            assert la==pl.LOOKAHEAD[1],la
        assert name(limits)=="Limits" and size(limits)==limit_size
        actual={name(c):location(c) for c in limits["children"]
                if c["tag"]=="DW_TAG_member" and "data_member_location" in c["attrs"]}
        assert actual==expected,actual
        matches+=1
    assert matches,("no linked PrintLine energy union",str(elf))
    if unified_energy:
        assert not any(n["tag"]=="DW_TAG_structure_type" and name(n)=="GuardedRamp"
                       for n in nodes.values()), "retired guarded ramp type present"
    layout["PreparedDirectProfile::Limits"]={"size":limit_size,"members":expected,"verified_references":matches}
    layout["PrintLine"]["members"]["anonymous_union"]=layout["PrintLine"]["members"].pop(None)
    assert sl.LAYOUT["PrintLine"][1]["lookahead"]==28
    return layout

original_layout=sl.dwarf_layout
sl.dwarf_layout=checked_layout

def measure(mod,img,delta,rate,start,acceleration,stop_after,negative=False,panel=False,cancel_wait_at=None):
    remaining=max(delta);primary="XYZ"[delta.index(remaining)]
    c,pc,addr,errors,o=mod.setup(img,owner=0,delta=delta,rate=rate,n=1,
        phase="cruise",advance=False,ratio=0,zcor=0,negative=negative,remaining=remaining)
    assert img.sizes["PrintLine::direct"]==(pl.SLOT_SIZE if COMPACT else 103) and img.sizes["PrintLine::queue"]==(pl.QUEUE_SIZE if COMPACT else 2477)
    assert o==(pl.SLOT_SIZE-103 if COMPACT else 0) and img.sizes["StepExecutor::stepClocks"] in (20,22)
    sign=-1 if negative else 1
    c.put(addr+102+o,5)
    if Z_DIR_OWNER and delta[2]:
        c.mem[0x10b]^=2 # force the initial electrical direction opposite to the command
    c.symput("motorWake",7,1,4);c.symput("motorWake",7,1,5)
    for a in range(2):c.symput("Printer::xyMotion",delta[a]*sign,4,20+a*8)
    c.symput("Printer::zMotion",delta[2]*sign,4,24)
    floor=start*start;ceiling=rate*rate;drop=2*acceleration
    for offset,value in ((28,ceiling),(32,floor),(36,drop),
        (40,(ceiling-floor+drop-1)//drop)):c.put(addr+offset-(4 if COMPACT else 0),value,4)
    c.put(addr+44-(4 if COMPACT else 0),1)
    if FAST_PROFILE:c.put(addr+45-(4 if COMPACT else 0),(16000000+rate-1)//rate,4)
    if panel:
        assert mod.direct_rise[img.board] and start==0
    rise_limit=min(drop,max(8,4*rate//3)) if panel else drop
    if mod.direct_rise[img.board]:c.put(addr+49-(4 if COMPACT else 0),rise_limit,4)
    profile_o=o+2 if COMPACT else o
    c.put(addr+88+profile_o,rate,2);c.put(addr+90+profile_o,start,2);c.put(addr+92+profile_o,start,2)
    total={a:0 for a in "XYZ"};epoch=0;last_edge=None;previous_energy=floor
    armed_energy=floor;short_gaps=late_calls=0;worst_short=0
    max_cycles=max_mask=peak_energy=tail=0;request_energy=None;request_pulses=None
    shortest=None;max_overshoot=0;calls=0
    peak_stack=0;mask_witness=None;costs={};high_min={};low_min={};falls={}
    cruise_samples=0;cruise_elapsed=0;cruise_cost=0
    dir_state=bool(c.mem[0x10b]&2);last_dir=None;last_z=None;dir_min=None;dir_edges=0
    assert stop_after is None or stop_after<remaining
    long_first_wait=remaining==1 and rate==1 and start==0
    assert cancel_wait_at is None or long_first_wait
    cancel_request_at=cancel_release=None
    previous_period=previous_own=0
    wait_vectors=0
    while c.get(addr+102+o):
        assert calls<(1100 if long_first_wait else remaining*5+100),(img.board,calls,remaining,c.get(addr+102+o))
        old_wait=c.symget("stepperWait",4)
        if long_first_wait and old_wait:
            wait_vectors+=1
        cancelled_here=cancel_wait_at is not None and calls==cancel_wait_at
        if cancelled_here:
            assert old_wait>0 and total[primary]==0 and c.get(addr+102+o) in (6,7)
            # Execute the linked foreground stop publication with IRQs closed,
            # after the preceding vector returns and before the next compare.
            old_task=c.get(addr+102+o)
            cancel_request_at=epoch-previous_period+previous_own
            c.cy=0;c.sreg=0;c.timer_live=False;c.edges=[];c.timeline=[];c.calls=[]
            c.run(img.find("PrintLine::stopDirectMove()"))
            assert c.cy+previous_own<previous_period and not c.edges
            assert c.get(addr+102+o)==old_task+2 and c.symget("stepperWait",4)==old_wait
            request_pulses=0;request_energy=c.symget("StepExecutor::stepClocks",4,0)
        if long_first_wait and old_wait:
            wait_snapshot=(bytes(c.mem[addr:addr+img.sizes["PrintLine::direct"]]),
                c.symget("StepExecutor::stepClocks",11,0))

        if stop_after is not None and request_pulses is None and total[primary]>=stop_after and c.get(addr+102+o) in (6,7):
            request_energy=c.symget("StepExecutor::stepClocks",4,0)
            request_pulses=total[primary]
            c.put(addr+102+o,c.get(addr+102+o)+2)
        old_phase=c.get(addr+102+o);old_energy=armed_energy
        c.timeline=[];c.edges=[];c.calls=[];c.timer_writes=[]
        c.cy=5;c.timer_live=True;c.sreg=0;c.mem[0x6f]=2
        c.timer0_phase=0;c.timer0_reads=0;c.timer0_flag_cleared_at_wrap=0
        c.run(17*4);calls+=1
        assert c.sp==0x21ff and not c.return_stack
        mask=sl.lt.windows(c.timeline,c.cy)
        longest=max(mask,key=lambda x:x[1]-x[0],default=(0,0))
        if longest[1]-longest[0]>max_mask:
            max_mask=longest[1]-longest[0]
            boundaries=[(t,hex(pc),img.labels.get(pc,""),depth) for t,pc,i,ocie,sp,depth in c.timeline
                        if longest[0]<=t<=longest[1]]
            mask_witness={"call":calls,"phase":old_phase,"range":longest,
                          "start":boundaries[:3],"end":boundaries[-3:],"calls":c.calls}
        peak_stack=max(peak_stack,0x21ff-c.minsp)
        max_cycles=max(max_cycles,c.cy)
        period=c.get(0x88,2)+1
        if long_first_wait:
            if calls==1:
                assert c.symget("stepperWait",4)+period-1==32000000
                assert not any(p in "XYZ" and s for p,s,t in c.edges)
            if old_wait:
                assert not any(p in "XYZ" and s for p,s,t in c.edges)
                if cancelled_here:
                    assert not c.get(addr+102+o) and not c.symget("stepperWait",4),("cancel not retired on next service",img.board,old_wait)
                    cancel_release=epoch+c.cy-cancel_request_at
                    assert cancel_release<=previous_period+c.cy
                else:
                    assert wait_snapshot==(bytes(c.mem[addr:addr+img.sizes["PrintLine::direct"]]),
                        c.symget("StepExecutor::stepClocks",11,0))
                    next_wait=c.symget("stepperWait",4)
                    assert period+next_wait>=old_wait
                    if next_wait:assert period+next_wait==old_wait
            if any(p==primary and s for p,s,t in c.edges):
                assert min(epoch+t for p,s,t in c.edges if p==primary and s)>=32000000
        previous_period,previous_own=period,c.cy
        if c.cy>=period:
            late_calls+=1
            assert not c.get(addr+102+o),("late active compare outside isolated timebase",img.board,c.cy,period)
        # The next event's actual edge phase can differ from this one.
        for axis in "XYZ":
            states=[s for p,s,t in c.edges if p==axis]
            assert states==[1,0]*(len(states)//2)
            total[axis]+=sum(states)
            rise=None
            for p,state,t in c.edges:
                if p!=axis:continue
                t+=epoch
                if state:
                    if axis in falls:low_min[axis]=min(low_min.get(axis,1<<32),t-falls[axis])
                    rise=t
                else:
                    assert rise is not None
                    high_min[axis]=min(high_min.get(axis,1<<32),t-rise)
                    falls[axis]=t
        if Z_DIR_OWNER:
            for pin,state,t in c.edges:
                t+=epoch
                if pin=="DIR_Z":
                    assert last_z is None or t-last_z>=4,("Z DIR hold",img.board)
                    last_dir=t;dir_state=bool(state);dir_edges+=1
                elif pin=="Z" and state:
                    assert dir_state==(sign>0),("wrong physical Z direction",img.board,sign)
                    if last_dir is not None:
                        gap=t-last_dir
                        assert gap>=4,("Z DIR setup",img.board,gap)
                        dir_min=gap if dir_min is None else min(dir_min,gap)
                    last_z=t
        times=[epoch+t for p,s,t in c.edges if p==primary and s]
        assert len(times)<=1
        if times:
            if last_edge is not None:
                gap=times[0]-last_edge
                shortest=gap if shortest is None else min(shortest,gap)
                ideal=math.ceil(32_000_000/(math.sqrt(previous_energy)+math.sqrt(armed_energy)))
                if gap<ideal:
                    short_gaps+=1;worst_short=max(worst_short,ideal-gap)
                max_overshoot=max(max_overshoot,gap-ideal)
            last_edge=times[0];previous_energy=armed_energy
        if c.get(addr+102+o):
            armed_energy=c.symget("StepExecutor::stepClocks",4,0)
            root=c.symget("StepExecutor::stepClocks",2,8)
            assert root==math.isqrt(armed_energy)
            assert floor<=armed_energy<=ceiling
            if panel and (times or (old_phase==5 and c.get(addr+102+o)==7)):
                left=c.get(addr+98+o,4)
                expected=(max(0,old_energy-drop) if request_energy is not None
                          else min(ceiling,old_energy+rise_limit,drop*(left-1)))
                assert armed_energy==expected,(img.board,left,armed_energy,expected)
            peak_energy=max(peak_energy,armed_energy)
        for i,axis in enumerate("XYZ"):
            if i<2:
                motor=c.symget("Printer::xyMotion",4,8+i*4,signed=True)
                direct=c.symget("Printer::xyMotion",4,16+i*8,signed=True)
                nominal=c.symget("Printer::xyMotion",4,i*4,signed=True)
            else:
                motor=c.symget("Printer::zMotion",4,0,signed=True)
                direct=c.symget("Printer::zMotion",4,20,signed=True)
                nominal=c.symget("Printer::zMotion",4,4,signed=True)
            assert motor==1000+sign*total[axis] and direct==sign*total[axis] and nominal==1000
        assert c.symget("StepExecutor::stepClocks",4,4)==total[primary]
        kind=("startup" if old_phase==5 else "retire" if not c.get(addr+102+o)
              else "wait" if not times else "cruise" if old_energy==armed_energy==ceiling
              else "accel" if armed_energy>old_energy else "brake" if armed_energy<old_energy else "flat")
        data=costs.setdefault(kind,{"calls":0,"cycles_max":0,"cycles_sum":0})
        data["calls"]+=1;data["cycles_max"]=max(data["cycles_max"],c.cy);data["cycles_sum"]+=c.cy
        if kind=="cruise":
            cruise_samples+=1;cruise_elapsed+=period;cruise_cost+=c.cy
        epoch+=period
    if request_pulses is None:assert total[primary]==remaining
    else:
        tail=total[primary]-request_pulses
        assert tail<=1+(request_energy-floor+drop-1)//drop
    assert c.get(addr+98+o,4,signed=True)==0
    if long_first_wait:
        assert wait_vectors and total[primary]==(1 if cancel_wait_at is None else 0)
        assert (cancel_release is None)==(cancel_wait_at is None)
    if Z_DIR_OWNER and total["Z"]:
        assert dir_edges==1 and dir_min is not None
    return dict(delta=delta,rate=rate,start=start,acceleration=acceleration,stop_after=stop_after,
        rise_limit=rise_limit,brake_limit=drop,panel=panel,
        negative=negative,calls=calls,pulses=total,tail=tail,max_cycles=max_cycles,max_mask=max_mask,
        short_gaps=short_gaps,worst_short_ticks=worst_short,shortest_gap_ticks=shortest,
        max_excess_ticks=max_overshoot,late_calls=late_calls,peak_energy=peak_energy,
        stack_bytes=peak_stack,mask_witness=mask_witness,costs=costs,high_min=high_min,low_min=low_min,
        cruise_samples=cruise_samples,cruise_elapsed=cruise_elapsed,cruise_cost=cruise_cost,
        elapsed_ticks=epoch,request_energy=request_energy,dir_setup_min=dir_min,dir_edges=dir_edges,
        longFirstWait=long_first_wait,waitVectors=wait_vectors,cancelWaitAt=cancel_wait_at,
        cancelRequestToOwnerRetireCycles=cancel_release)

def measure_queue_energy(mod,img,delta,maximum,accel,initial_scale,pause):
    """Full Timer1 vectors; no nested peripheral timing or release claim."""
    length=max(delta)
    c,pc,addr,errors,o=mod.setup(img,owner=1,delta=delta,rate=maximum,n=1,
        phase="cruise",advance=False,ratio=0,zcor=0,remaining=length)
    assert COMPACT and o == pl.SLOT_SIZE-103 and img.sizes["PrintLine::queue"]==pl.QUEUE_SIZE
    assert img.sizes["StepExecutor::stepClocks"]==22
    clock=img.addr("StepExecutor::stepClocks")+11
    queue=img.addr("PrintLine::queue")+pl.QUEUE_METADATA
    c.put(queue,0,2) # inactive but one fully published queue slot
    c.put(addr+pl.ACCELERATION,accel,4)
    assert "StepExecutor::stepsPerTimerCall" not in img.sizes # sole-slot image
    c.symput("motorWake",31,1,4);c.symput("motorWake",31,1,5)
    c.symput("StepExecutor::directionOwner",0)
    c.symput("Printer::digitCompensation",initial_scale,2,21)
    c.symput("Printer::pause",0,1,0)
    c.symput("stepperWait",0,4)
    before=0;armed=0;armed_ticks=0;scale=initial_scale;epoch=0
    pulse_count=waits=restarts=max_cycles=max_mask=stack=0
    pause_state=0;previous_edge=None;shortest_slack=None
    rows=[];total={a:0 for a in "XYZ"};drop=2*accel;ceiling=maximum**2
    def expected(left,boundary):
        # Independent unbounded integer oracle with exact endpoint roots.
        rate=maximum*1024//scale if scale else maximum
        low=max(0,boundary-drop)
        high=min(ceiling,boundary+drop,drop*(left-1))
        assert low<=high
        end=max(low,min(high,rate**2))
        denom=math.isqrt(boundary)+math.isqrt(end)
        if denom:
            ticks=(32000000+denom-1)//denom
        else:
            peak=math.isqrt(min(ceiling,accel))
            den=maximum*1024
            numerator=32000000*(scale or 1024)
            ticks=max((32000000+peak-1)//peak,(numerator+den-1)//den)
        return end,ticks
    for _ in range(3000):
        old_left=c.get(addr+pl.REMAINING,4,signed=True)
        old_active=c.get(queue,2)
        old_wait=c.symget("stepperWait",4)
        old_epochs=c.get(clock+10)
        if pause and pause_state==0 and old_active and old_wait:
            c.symput("Printer::pause",6,1,0)
            pause_state=1
        elif pause_state==2:
            c.symput("Printer::pause",0,1,0)
            scale=0
            c.symput("Printer::digitCompensation",scale,2,21)
            pause_state=3
        elif pulse_count==2 and scale!=2048:
            scale=2048
            c.symput("Printer::digitCompensation",scale,2,21)
        elif pulse_count==4 and scale!=0:
            scale=0
            c.symput("Printer::digitCompensation",scale,2,21)
        c.timeline=[];c.edges=[];c.calls=[];c.timer_writes=[]
        c.cy=5;c.timer_live=True;c.sreg=0;c.mem[0x6f]=2
        c.timer0_phase=0;c.timer0_reads=0;c.timer0_flag_cleared_at_wrap=0
        c.run(17*4)
        assert c.sp==0x21ff and not c.return_stack
        max_cycles=max(max_cycles,c.cy);stack=max(stack,0x21ff-c.minsp)
        max_mask=max(max_mask,max((b-a for a,b in sl.lt.windows(c.timeline,c.cy)),default=0))
        left=c.get(addr+pl.REMAINING,4,signed=True)
        rises={axis:[epoch+t for p,s,t in c.edges if p==axis and s] for axis in "XYZ"}
        for axis in "XYZ":
            states=[s for p,s,t in c.edges if p==axis]
            assert states==[1,0]*len(rises[axis])
            total[axis]+=len(rises[axis])
        assert len(rises["X"])<=1
        if pause_state==1:
            assert old_wait and left==old_left and not any(rises.values())
            assert c.get(clock+10)==2 and c.get(clock,4)==armed
            pause_state=2;kind="pause"
        elif not old_active or old_epochs==2:
            assert left==old_left and not any(rises.values())
            before=0;armed,armed_ticks=expected(left,before)
            if old_epochs==2:restarts+=1
            previous_edge=None
            kind="start" if not old_active else "resume"
        elif old_wait:
            assert left==old_left and not any(rises.values())
            assert c.get(clock,4)==armed and c.get(clock+8,2)==math.isqrt(armed)
            waits+=1;kind="wait"
        else:
            assert left==old_left-1 and len(rises["X"])==1
            pulse_count+=1
            if previous_edge is not None:
                slack=rises["X"][0]-previous_edge-armed_ticks
                shortest_slack=slack if shortest_slack is None else min(shortest_slack,slack)
                assert slack>=0,("short armed primary interval",img.board,slack)
            previous_edge=rises["X"][0]
            assert c.symget("StepExecutor::queuedRate",2)==(math.isqrt(armed) if left else 0)
            before=armed
            if left:armed,armed_ticks=expected(left,before)
            kind="slot" if left else "retire"
        if left and kind not in ("pause",):
            assert c.get(clock,4)==armed and c.get(clock+8,2)==math.isqrt(armed)
            assert c.symget("StepExecutor::stepIntervalTicks",4)==armed_ticks
            assert c.get(clock+10)==0
        for axis,i in (("X",0),("Y",1)):
            assert c.symget("Printer::xyMotion",4,4*i,signed=True)==1000+total[axis]
            assert c.symget("Printer::xyMotion",4,8+4*i,signed=True)==1000+total[axis]
        period=c.get(0x88,2)+1
        # The isolated emulator does not model a compare arriving while
        # Timer1 is self-masked. Do not silently continue past that bound.
        assert c.cy<period or not left,(img.board,kind,c.cy,period)
        # Cost of the actual full vector, classified by the NEXT armed
        # energy transition (not by requested nominal velocity).
        profile_phase=None;denominator=None
        if kind=="slot":
            profile_phase="accel" if armed>before else "brake" if armed<before else "plateau"
            denominator=math.isqrt(before)+math.isqrt(armed)
        rows.append(dict(kind=kind,remaining=left,cycles=c.cy,top=period-1,
                         wait=c.symget("stepperWait",4),scale=scale,profilePhase=profile_phase,
                         denominator=denominator,
                         quotientCalls=sum("queuedEnergyPeriod(" in n for n,_ in c.calls),
                         integerRootCalls=sum("HAL::integerSqrt(" in n for n,_ in c.calls)))
        epoch+=period
        if not left:
            assert c.get(queue,2)==0 and c.get(queue+4)==0
            break
    assert pulse_count==length and total["X"]==delta[0] and total["Y"]==delta[1]
    if pause:assert restarts==1 and pause_state==3
    phase_cost={}
    for phase in ("accel","plateau","brake"):
        samples=[r for r in rows if r["profilePhase"]==phase]
        if samples:
            phase_cost[phase]=dict(calls=len(samples),cyclesSum=sum(r["cycles"] for r in samples),
                cyclesMax=max(r["cycles"] for r in samples),cyclesMin=min(r["cycles"] for r in samples),
                quotientCalls=sum(r["quotientCalls"] for r in samples),
                fastDenominatorCalls=sum(r["quotientCalls"] for r in samples if r["denominator"]>=8192),
                integerRootCalls=sum(r["integerRootCalls"] for r in samples))
    if maximum>=5000:
        assert set(phase_cost)=={"accel","plateau","brake"},(img.board,phase_cost)
        assert any(p["fastDenominatorCalls"] for p in phase_cost.values()),(img.board,phase_cost)
    return dict(delta=delta,maximum=maximum,acceleration=accel,initialScale=initial_scale,
                paused=pause,calls=len(rows),waits=waits,restarts=restarts,maxCycles=max_cycles,
                maxMask=max_mask,stack=stack,minimumArmedSlack=shortest_slack,
                profileCosts=phase_cost,trace=rows)

def measure_queue_join(mod,img,mode):
    """Two published AVR queue slots; actual vector execution and GPIO.

    Isolated CTC service only; the foreground pair planner and asynchronous
    interrupt admission have their separate exact-image/host proofs.
    """
    assert mode in ("nominal","reduced","pause","blocked","starved")
    first=(24,23,0,0);second=(12,24,0,0)
    maximum=5000;accel=100000;drop=2*accel
    # Common physical speed for equal X/Y step calibration, with the
    # nominal right endpoint rounded down in its own primary coordinate.
    nominal_exit=1700
    nominal_entry=int(nominal_exit*math.hypot(*first[:2])/math.hypot(*second[:2]))
    assert nominal_entry**2<=max(second)*drop
    kw=dict(owner=1,rate=maximum,n=1,phase="cruise",advance=False,ratio=0,zcor=0)
    c,_,a,_,o=mod.setup(img,delta=first,remaining=max(first),**kw)
    d,_,seed,_,_=mod.setup(img,delta=second,remaining=max(second),**kw)
    assert COMPACT and o == pl.SLOT_SIZE-103 and img.sizes["PrintLine::queue"]==pl.QUEUE_SIZE
    assert a==img.addr("PrintLine::queue")
    b=a+pl.SLOT_SIZE
    c.mem[b:b+pl.SLOT_SIZE]=d.mem[seed:seed+pl.SLOT_SIZE]
    for addr,start,end in ((a,0,nominal_exit),(b,nominal_entry,0)):
        c.put(addr+pl.ACCELERATION,accel,4)
        c.put(addr+pl.V_START,start,2);c.put(addr+pl.V_END,end,2)
    if mode=="blocked":c.put(b+1,c.get(b+1)|128)
    q=a+pl.QUEUE_METADATA
    c.put(q,0,2);c.put(q+2,0)
    count=1 if mode=="starved" else 2
    c.put(q+3,count);c.put(q+4,count)
    c.symput("motorWake",31,1,4);c.symput("motorWake",31,1,5)
    c.symput("StepExecutor::directionOwner",0)
    c.symput("StepExecutor::queuedRate",0,2)
    c.symput("Printer::pause",0,1,0)
    c.symput("stepperWait",0,4)
    clock=img.addr("StepExecutor::stepClocks")+11
    scale=20480 if mode=="reduced" else 0
    c.symput("Printer::digitCompensation",scale,2,21)
    reserved=mode not in ("blocked","starved")
    exit_energy=nominal_exit**2 if reserved else 0
    epoch=0;armed=0;ticks=0;previous=None;paused=False;resumed=False
    joined=False;total={axis:0 for axis in "XYZ"};rows=[]
    def expect(before,left,exit_limit,braking):
        target=0 if braking else (maximum*1024//(scale or 1024))**2
        lower=max(0,before-drop)
        upper=min(maximum**2,before+drop,exit_limit+drop*(left-1))
        assert lower<=upper
        end=max(lower,min(upper,target))
        denom=math.isqrt(before)+math.isqrt(end)
        if denom:
            period=(32000000+denom-1)//denom
        else:
            peak=math.isqrt(min(maximum**2,accel))
            den=maximum*1024
            period=max((32000000+peak-1)//peak,
                       (32000000*(scale or 1024)+den-1)//den)
        return end,period
    for _ in range(1500):
        active=c.get(q,2);old=active or a
        left=c.get(old+pl.REMAINING,4)
        wait=c.symget("stepperWait",4)
        old_phase=c.get(clock+10)
        if mode=="pause" and not paused and active==a and left==1 and not wait:
            c.symput("Printer::pause",6,1,0);paused=True
        if paused and not resumed and active==b and old_phase==2:
            c.symput("Printer::pause",0,1,0);resumed=True
        braking=paused and not resumed
        c.timeline=[];c.edges=[];c.calls=[];c.timer_writes=[]
        c.cy=5;c.timer_live=True;c.sreg=0;c.mem[0x6f]=2
        c.timer0_phase=0;c.timer0_reads=0;c.timer0_flag_cleared_at_wrap=0
        c.run(17*4)
        assert c.sp==0x21ff and not c.return_stack
        now=c.get(q,2);remain=c.get(old+pl.REMAINING,4)
        rises={axis:[epoch+t for p,v,t in c.edges if p==axis and v] for axis in "XYZ"}
        for axis in "XYZ":
            states=[v for p,v,t in c.edges if p==axis]
            assert states==[1,0]*len(rises[axis])
            total[axis]+=len(rises[axis])
        kind="wait"
        if not active or old_phase==2:
            assert now==old and left==remain and not any(rises.values())
            assert c.symget("StepExecutor::queuedRate",2)==0
            limit=exit_energy if old==a else 0
            armed,ticks=expect(0,left,limit,False)
            previous=None;kind="start"
        elif wait:
            assert now==old and remain==left and not any(rises.values())
        else:
            primary="X" if old==a else "Y"
            assert remain==left-1 and len(rises[primary])==1
            if previous is not None:
                assert rises[primary][0]-previous>=ticks,(img.board,mode,"primary gap",rises[primary][0]-previous,ticks)
            previous=rises[primary][0]
            actual=math.isqrt(armed)
            kind="slot"
            if remain:
                assert now==old and c.symget("StepExecutor::queuedRate",2)==actual
                if braking and not actual:
                    assert c.get(clock+10)==2;kind="stationary"
                else:
                    armed,ticks=expect(armed,remain,exit_energy if old==a else 0,braking)
            elif old==a and reserved:
                assert now==b and c.get(q+2)==1 and c.get(q+4)==1
                entry=nominal_entry*actual//nominal_exit
                assert entry>0 and c.symget("StepExecutor::queuedRate",2)==entry
                assert c.get(b+pl.REMAINING,4)==max(second)
                assert c.symget("StepExecutor::queuedPrimarySteps",4)==max(second)
                armed,ticks=expect(entry**2,max(second),0,braking)
                joined=True;kind="join"
            else:
                assert not now and c.symget("StepExecutor::queuedRate",2)==0
                kind="retire"
        if kind not in ("retire","stationary"):
            assert c.get(clock,4)==armed and c.get(clock+8,2)==math.isqrt(armed)
            assert c.symget("StepExecutor::stepIntervalTicks",4)==ticks
            assert c.symget("StepExecutor::queuedExitEnergy",4)==(exit_energy if now==a else 0)
        period=c.get(0x88,2)+1
        assert c.cy<period or kind=="retire",(img.board,mode,kind,c.cy,period)
        rows.append(dict(kind=kind,slot="a" if old==a else "b",remaining=remain,
                         ownCycles=c.cy,top=period-1,wait=c.symget("stepperWait",4),
                         rate=c.symget("StepExecutor::queuedRate",2)))
        epoch+=period
        if kind=="retire":break
    assert joined==reserved and rows[-1]["kind"]=="retire"
    assert total["X"]==first[0]+(second[0] if reserved else 0)
    assert total["Y"]==first[1]+(second[1] if reserved else 0)
    assert total["Z"]==0
    for axis,i in (("X",0),("Y",1)):
        assert c.symget("Printer::xyMotion",4,4*i,signed=True)==1000+total[axis]
        assert c.symget("Printer::xyMotion",4,8+4*i,signed=True)==1000+total[axis]
    if mode=="pause":assert paused and resumed
    return dict(mode=mode,joined=joined,calls=len(rows),nominalExit=nominal_exit,
                nominalEntry=nominal_entry,maxCycles=max(r["ownCycles"] for r in rows),trace=rows)

def vector_prefix(evidence, board):
    # This is a lower bound, not a sampled shortest pulse path. The
    # unconditional contiguous prologue executes before any STEP GPIO.
    # Reject unexpected instructions rather than count arbitrary code.
    path=evidence/board/"disassembly.txt"
    data=path.read_text()
    start=data.index("<__vector_17>:")
    cycles=0
    for line in data[start:].splitlines()[1:]:
        m=re.match(r"\s*[0-9a-f]+:\s+(?:[0-9a-f]{2} )+\s*(\w+)\b",line)
        if not m:continue
        op=m[1]
        if op not in ("push","in","eor"):break
        cycles+=2 if op=="push" else 1
    assert cycles>=51,("primary edge entry-prefix contract",board,cycles)
    return cycles

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--evidence",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--optimized",action="store_true")
    p.add_argument("--extended",action="store_true")
    p.add_argument("--phase-anchor",action="store_true")
    p.add_argument("--compact",action="store_true")
    p.add_argument("--z-dir-owner",action="store_true")
    a=p.parse_args()
    global FAST_PROFILE,COMPACT,Z_DIR_OWNER,QUEUE_ENERGY
    COMPACT=a.compact
    Z_DIR_OWNER=a.z_dir_owner
    FAST_PROFILE=a.optimized
    QUEUE_ENERGY='constexpr bool energyQueued = forQueue == FOR_QUEUE;' in (a.evidence/'RF1000/build/sketch/StepExecutor.cpp').read_text()
    mod=load_interpreter(a.evidence)
    result={"scope":__doc__,"boards":{}}
    with tempfile.TemporaryDirectory() as d:
        archive=Path(d)/"energy.zip"
        result["candidate_sha"],meta=sl.evidence(a.evidence,archive)
        for board in sl.lt.BOARDS:
            img=mod.Image(archive,board)
            if Z_DIR_OWNER:img.step_pins[(0x10b,1)]="DIR_Z"
            rows=[]
            for delta,rate,start,accel in (((600,0,0,0),15238,3000,228570),
                ((0,0,600,0),11520,1000,128000),((128,63,29,0),10000,3000,228570)):
                for cut in (None,max(delta)//2):
                    rows.append(measure(mod,img,delta,rate,start,accel,cut))
            if mod.direct_rise[board]:
                for cut in (None,64):
                    rows.append(measure(mod,img,(128,0,0,0),4800,0,228570,cut,panel=True))
            if a.extended and 'StepExecutor::stoppedBeforeFirstDirectSlot()' in (a.evidence/board/'build/sketch/StepExecutor.cpp').read_text():
                # All axes, both directions, one stationary 32M slot. The
                # three cancellation points are before early/middle/late
                # continuation vectors, not fabricated skipped timer work.
                for axis in range(3):
                    delta=tuple(int(i==axis) for i in range(4))
                    for negative in (False,True):
                        rows.append(measure(mod,img,delta,1,0,62,None,negative=negative,panel=True))
                    for at in (1,488,974):
                        rows.append(measure(mod,img,delta,1,0,62,None,
                            negative=bool(at&1),panel=True,cancel_wait_at=at))
            if a.extended:
                # A stop at cruise, NOT a short triangle already braking.
                for delta,rate,start,accel in (((2400,0,0,0),15238,990,228570),
                    ((0,0,2400,0),11520,192,128000),((1600,970,344,0),15238,990,228570)):
                    row=measure(mod,img,delta,rate,start,accel,800)
                    assert row["request_energy"]==rate*rate and row["tail"]<max(delta)-800,row
                    rows.append(row)
                rows.append(measure(mod,img,(600,0,0,0),15238,990,228570,50,negative=True))
            if Z_DIR_OWNER:
                rows.append(measure(mod,img,(0,0,600,0),11520,192,128000,50,negative=True))
                rows.append(measure(mod,img,(600,364,128,0),15238,990,228570,50,negative=True))
            if a.phase_anchor:meta[board]["unconditional_vector_prefix_cycles"]=vector_prefix(a.evidence,board)
            result["boards"][board]={"metadata":meta[board],"paths":rows}
            if QUEUE_ENERGY:
                queue_rows=[measure_queue_energy(mod,img,delta,rate,accel,scale,pause)
                    for delta,rate,accel,scale,pause in (
                        ((8,0,0,0),1000,100000,20480,True),
                        ((17,7,0,0),1000,100000,0,False),
                        ((32,11,0,0),4000,228570,0,False),
                        ((224,0,0,0),6000,228570,0,False),
                        ((128,63,0,0),5000,512000,0,False))]
                result["boards"][board]["queueEnergy"]=queue_rows
                if "StepExecutor::queuedExitEnergy" in img.sizes:
                    joins=[measure_queue_join(mod,img,mode) for mode in
                           ("nominal","reduced","pause","blocked","starved")]
                    result["boards"][board]["queueJoins"]=joins
                    print(board,"continuous queue replay",len(joins),"cases",
                          sum(j["calls"] for j in joins),"vectors",
                          "max sampled cycles",max(j["maxCycles"] for j in joins),flush=True)
                print(board,"queue-energy full vectors",sum(r["calls"] for r in queue_rows),
                    "max sampled cycles",max(r["maxCycles"] for r in queue_rows),
                    "waits",sum(r["waits"] for r in queue_rows),"restarts",sum(r["restarts"] for r in queue_rows),flush=True)
            print(board,"calls",sum(r["calls"] for r in rows),
                "max_cycles",max(r["max_cycles"] for r in rows),
                "max_mask",max(r["max_mask"] for r in rows),
                "short_gaps",sum(r["short_gaps"] for r in rows),flush=True)
            if 'void finishSenseOffsetService(' in (a.evidence/board/'build/sketch/PressureFeatures.cpp').read_text():
                from sense_offset_linked import measure as measure_sense_offset
                observer=measure_sense_offset(sl,mod,img,a.evidence,dwarf_layout=original_layout)
                result["boards"][board]["senseOffset"]=observer
                print(board,"SenseOffset actual Timer1",len(observer["cases"]),"finite paths; max observed own/mask cycles",
                      observer["maximumObservedOwnCycles"],observer["maximumObservedMaskCycles"],flush=True)
            a.out.write_text(json.dumps(result,indent=2)+"\n")
        if a.phase_anchor:
            assert all(v>=31 for b in result["boards"].values() for row in b["paths"] for k in ("high_min","low_min") for v in row[k].values()), "electrical STEP minimum"
        if a.optimized:
            # Measured minimum is required, not just recorded.
            assert all(not row["short_gaps"] for b in result["boards"].values() for row in b["paths"]), "short physical primary gap"

if __name__=="__main__":main()
