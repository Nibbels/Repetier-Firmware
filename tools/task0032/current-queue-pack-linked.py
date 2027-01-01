#!/usr/bin/env python3
"""Actual compact linked queued pack cost/edge matrix, not a governor.

Vary admitted pack size independently of legacy threshold. No assertion
that a CPU-feasible pack is mechanically or electrically suitable.
"""
import printline_layout as pl
import argparse
import importlib.util
import itertools
import json
import math
import re
import tempfile
from pathlib import Path

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--evidence",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--extended",action="store_true",help="Include ramp phases, reverse motion and compensation; isolated admitted packs, not a planner trace")
    p.add_argument("--z-admission",action="store_true",help="Require physical Z floor and allow a whole-slot truncated admitted pack")
    p.add_argument("--z-single",action="store_true",help="Require exactly one delivered slot and one next slot for Z-primary execution")
    a=p.parse_args()
    spec=importlib.util.spec_from_file_location("energy",Path(__file__).with_name("current-direct-energy-linked.py"))
    el=importlib.util.module_from_spec(spec);spec.loader.exec_module(el)
    el.FAST_PROFILE=el.COMPACT=el.QUEUE_ENERGY=True
    mod=el.load_interpreter(a.evidence)
    result={"scope":__doc__,"extended":a.extended,"z_admission":a.z_admission,"boards":{}}
    with tempfile.TemporaryDirectory() as d:
        archive=Path(d)/"firmware.zip"
        result["candidate_sha"],meta=el.sl.evidence(a.evidence,archive)
        result["metadata"]=meta
        for board in el.sl.lt.BOARDS:
            img=mod.Image(archive,board)
            # Locate the explicit completed-slot admission NOP. The
            # source annotation locates it; actual traces must confirm
            # opcode, SEI predecessor, count, and self exclusion.
            listing=(a.evidence/board/"disassembly.txt").read_text()
            markers={int(pc,16) for pc in re.findall(
                r'independent of LTO\.\s*\n\s*HAL::allowInterrupts\(\);\s*\n\s*asm volatile\("nop" ::: "memory"\);\s*\n\s*([0-9a-f]+):[^\n]*\bnop\b',listing)}
            assert len(markers)==2,(board,markers)
            assert all(img.code[pc][1]=="nop" and img.code[pc-2][1]=="sei" for pc in markers)
            rows=[]
            for name,delta,rates in (
                ("X",(100,0,0,0),(5000,10000,15238)),
                ("XY",(100,61,0,0),(5000,10000,15238)),
                ("Z",(0,0,100,0),(5000,10000,11520)),
                ("XYZ",(100,61,29,0),(5000,10000,15238)),
                ("XYE",(100,61,0,23),(5000,10000,15238)),
                ("XYZE",(100,61,29,23),(5000,10000,15238)),
                ("E",(0,0,0,100),(5000,10000)),
                ("E-dominant",(41,27,0,100),(5000,10000))):
                primary=max(range(4),key=lambda i:delta[i])
                modes=[("cruise",False,0,0)]
                if a.extended:
                    modes += [("accel",False,0,0),("decel",False,0,0),
                              ("cruise",True,0,0)]
                    if delta[0] or delta[1] or delta[2]:
                        modes += [("cruise",False,0,4),("cruise",True,0,4)]
                    if delta[3]:
                        modes += [("cruise",False,0.25,4),("cruise",True,0.25,4)]
                for rate,n,advance,(phase,negative,ratio,zcor) in itertools.product(
                        rates,(1,),(False,True) if delta[3] else (False,),modes):
                    # One already admitted queue slot. Timer0 is not run in
                    # this isolated admission/cost test. E output is debt.
                    c,pc,addr,errors,o=mod.setup(img,owner=1,delta=delta,rate=rate,n=n,
                        phase=phase,advance=advance,ratio=ratio,zcor=zcor,negative=negative,remaining=100)
                    assert o == pl.SLOT_SIZE-103 and img.sizes["PrintLine::queue"]==pl.QUEUE_SIZE
                    assert "StepExecutor::stepsPerTimerCall" not in img.sizes
                    # Seed a reachable armed endpoint, not the old time integrator.
                    accel=228570;drop=2*accel;ceiling=rate**2
                    armed=min(ceiling if phase=="cruise" else (rate//2)**2,drop*99)
                    clock=img.addr("StepExecutor::stepClocks")+11
                    c.put(addr+pl.ACCELERATION,accel,4)
                    c.put(clock,armed,4);c.put(clock+4,(ceiling+drop-1)//drop,4)
                    c.put(clock+8,math.isqrt(armed),2);c.put(clock+10,0)
                    c.symput("StepExecutor::queuedCadenceScale",65535,2)
                    c.symput("motorWake",31,1,4);c.symput("motorWake",31,1,5)
                    c.mem[0x6f]=2;c.cy=5;c.timer_live=True;c.sreg=0
                    c.run(17*4)
                    assert c.sp==0x21ff and not c.return_stack
                    done=100-c.get(addr+98+o,4,signed=True)
                    assert done==1,(board,name,rate,n,done)
                    expected_energy=min(ceiling,armed+drop,drop*98)
                    assert expected_energy>=max(0,armed-drop)
                    assert c.get(clock,4)==expected_energy
                    assert c.get(clock+8,2)==math.isqrt(expected_energy)
                    counts={};min_high={};min_low={};min_gap={};short_gap={}
                    nominal_expected=[]
                    for axis in range(4):
                        initial=delta[primary]//2 if axis<3 else 0
                        expected=max(0,(done*delta[axis]-initial+delta[primary]-1)//delta[primary])
                        nominal_expected.append(expected)
                        assert c.get(errors+4*axis,4,signed=True)==initial-done*delta[axis]+expected*delta[primary], (board,name,phase,n,axis)
                    sign=-1 if negative else 1
                    zmotor=c.symget("Printer::zMotion",4,0,signed=True)-1000
                    znominal=c.symget("Printer::zMotion",4,4,signed=True)-1000
                    zapplied=c.symget("Printer::zMotion",4,16,signed=True)
                    assert znominal==sign*nominal_expected[2], (board,name,phase,n,znominal)
                    assert zmotor==znominal+zapplied, (board,name,phase,n,zmotor,znominal,zapplied)
                    ecmp_sign=mod.ecmp_sign(board,sign,bool(delta[0] or delta[1]))
                    extra=abs(ecmp_sign*nominal_expected[3]//4) if ratio else 0
                    if ratio and not ecmp_sign:
                        assert c.symget("Printer::extrusionCompensation",4,4)==0
                    for axis,pin in enumerate(("X","Y","Z","E0")):
                        edges=[(s,t) for pn,s,t in c.edges if pn==pin]
                        assert [s for s,t in edges]==[1,0]*(len(edges)//2)
                        count=len(edges)//2
                        counts[pin]=count
                        initial=delta[primary]//2 if axis<3 else 0
                        expected=max(0,(done*delta[axis]-initial+delta[primary]-1)//delta[primary])
                        if axis==2 and zcor:
                            expected=abs(zmotor)
                        if axis==3:
                            expected+=extra
                        assert count==(0 if axis==3 and (advance or img.sizes["Printer::extrusionOutput"]==17) else expected),(board,name,n,phase,negative,ratio,zcor,pin,count,expected)
                        if count:
                            min_high[pin]=min(edges[i+1][1]-edges[i][1] for i in range(0,len(edges),2))
                        if count>1:
                            min_low[pin]=min(edges[i+2][1]-edges[i+1][1] for i in range(0,len(edges)-2,2))
                            gaps=[edges[i+2][1]-edges[i][1] for i in range(0,len(edges)-2,2)]
                            min_gap[pin]=min(gaps)
                            if a.z_admission and axis==2:
                                assert min(gaps)>=512,(board,name,phase,n,done,gaps)
                            # Primary-only comparison; secondary axes have
                            # their own Bresenham pattern, not this period.
                            if axis==primary:short_gap[pin]=sum(g*rate<16000000 for g in gaps)
                    # Electrical timing is an acceptance criterion, not
                    # just a diagnostic count. All fitted STEP outputs.
                    assert all(v>=31 for v in min_high.values()),(board,name,n,phase,"STEP HIGH",min_high)
                    assert all(v>=31 for v in min_low.values()),(board,name,n,phase,"STEP LOW",min_low)
                    if advance or img.sizes["Printer::extrusionOutput"]==17:
                        pending=c.symget("Printer::extrusionOutput",2,0,signed=True)
                        lead=c.symget("Printer::extrusionOutput",2,2,signed=True)
                        assert pending-lead==sign*(nominal_expected[3]+extra),(board,name,phase,n,pending,lead)
                    # Charge actual execution from entry through the first
                    # slot, each additional complete slot, and the tail.
                    # If a pack truncates, the failed admission work is
                    # charged to its tail, not counted as a delivered slot.
                    slot_ends=[]
                    for i,(t,pc,I,ocie,sp,depth) in enumerate(c.timeline):
                        if pc in markers:
                            assert I and not ocie and i>0 and c.timeline[i-1][1]==pc-2
                            slot_ends.append(t+1) # one-cycle NOP
                    assert len(slot_ends)==done,(board,name,n,done,slot_ends)
                    first=slot_ends[0]
                    subsequent=[b-a for a,b in zip(slot_ends,slot_ends[1:])]
                    tail=c.cy-slot_ends[-1]
                    assert first+sum(subsequent)+tail==c.cy and tail>=0
                    windows=el.sl.lt.windows(c.timeline,c.cy)
                    rows.append(dict(move=name,delta=delta,rate=rate,pack=n,completed=done,advance=advance,
                        phase=phase,negative=negative,ecmp_ratio=ratio,zcor_target=zcor,
                        nominal_expected=nominal_expected,z_motor_delta=zmotor,z_nominal_delta=znominal,
                        z_applied_delta=zapplied,advance_pending=c.symget("Printer::extrusionOutput",2,0,signed=True),
                        advance_lead=c.symget("Printer::extrusionOutput",2,2,signed=True),
                        cycles=c.cy,stack=0x21ff-c.minsp,
                        firstCompletedSlotCycles=first,additionalCompletedSlotCycles=subsequent,groupTailCycles=tail,
                        mask=max((b-a for a,b in windows),default=0),
                        next_top=c.get(0x88,2),next_pack=1,
                        counts=counts,min_high=min_high,min_low=min_low,min_gap=min_gap,
                        primary_short_gaps=short_gap,
                        exclusive_fraction_at_requested_rate=c.cy*rate/(16000000*done),
                        exclusive_slack_at_requested_rate=(16000000*done)//rate-c.cy))
            result["boards"][board]=rows
            print(board,len(rows),"actual queue packs; one-slot max cycles",max(x["cycles"] for x in rows if x["pack"]==1),
                "truncated packs",sum(x["completed"]<x["pack"] for x in rows),
                "short primary gaps",sum(sum(x["primary_short_gaps"].values()) for x in rows),
                "electrical low violations",sum(sum(v<31 for v in x["min_low"].values()) for x in rows),flush=True)
            a.out.write_text(json.dumps(result,indent=2)+"\n")
if __name__=="__main__":
    main()
