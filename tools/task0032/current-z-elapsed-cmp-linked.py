#!/usr/bin/env python3
"""Actual linked idle Z-CMP ramp, reversals and settled restart.

Timer1 CTC isolated chronology is checked at each vector. No nested ISR
simulation, motor dynamics, or physical printer qualification.
"""
import printline_layout as pl
import argparse
import importlib.util
import json
from pathlib import Path
import tempfile


def measure(mod, el, img, negative, cmp_deadline=False):
    c, pc, move, errors, o = mod.setup(img, owner=1, delta=(100,0,0,0),
        rate=10000, n=1, phase="cruise", advance=False,
        ratio=0, zcor=0, negative=negative, remaining=100)
    assert o == pl.SLOT_SIZE-103 and img.sizes["PrintLine::queue"] == pl.QUEUE_SIZE
    assert [s for n,s in img.sizes.items() if "ZMotion::correctionCadence_" in n] == [1]
    assert [s for n,s in img.sizes.items() if "ZMotion::physicalClock_" in n] == [5]
    c.put(img.addr("PrintLine::queue")+pl.QUEUE_METADATA,0,5)
    assert c.symget("PrintLine::direct",1,pl.TASK)==0
    c.symput("motorWake",31,1,4)
    c.symput("motorWake",31,1,5)
    c.put(0x88,3000,2)
    c.mem[0x36]=0
    img.step_pins[(0x10b,1)]="DIR_Z"
    direction=1 if c.mem[0x10b]&2 else -1
    last_dir=last_rise=last_fall=None
    last_cmp_direction=0
    next_level=15
    epoch=0
    applied=0
    max_cycles=max_mask=0
    pulses=0
    calls=0
    service_only=0
    intervals=[]
    highs=[]
    lows=[]
    setups=[]
    holds=[]
    sign=-1 if negative else 1

    def publish(target):
        c.symput("Printer::zMotion",target,4,12)

    def invoke(target):
        nonlocal epoch, applied, calls, pulses, max_cycles, max_mask, service_only
        nonlocal last_dir, last_rise, last_fall, direction, next_level, last_cmp_direction
        top=c.get(0x88,2)
        original_top=top
        nominal_wait=c.symget("stepperWait",4) if cmp_deadline else 0
        old_relax=c.symget("Printer::extrusionOutput",1,4)
        c.cy=5;c.sreg=0;c.mem[0x6f]=2;c.timer_live=True
        c.timeline=[];c.edges=[];c.calls=[];c.timer_writes=[]
        c.timer0_phase=0;c.timer0_reads=0;c.timer0_flag_cleared_at_wrap=0
        pending=target-applied
        c.run(17*4);calls+=1
        assert c.sp==0x21ff and not c.return_stack
        if nominal_wait:
            service_only+=1
            assert c.symget("Printer::extrusionOutput",1,4)==old_relax
        high_byte=top>>8
        for t,addr,value in c.timer_writes:
            if addr==0x89:
                assert t<top+1
                high_byte=value
            elif addr==0x88:
                assert t<top+1
                top=(high_byte<<8)|value
                assert t<=top
        # Fail closed with the exact executed tail and register writes.
        # The archived CPU does not synthesize CTC flags; a match during
        # this invocation is outside its isolated chronology contract.
        if top!=c.get(0x88,2) or c.cy>=top+1:
            last_write=max(t for t,a,v in c.timer_writes if a==0x88)
            witness={"board":img.board,"negative":negative,"call":calls,
                "target":target,"applied":applied,"pending":pending,
                "epoch":epoch,"entry_top":original_top,"entry_remainder":nominal_wait,
                "expected_top":top,"register_top":c.get(0x88,2),
                "return_cycle":c.cy,"new_remainder":c.symget("stepperWait",4) if cmp_deadline else None,
                "writes":c.timer_writes,"edges":c.edges,
                "tail":[(t,hex(pc),img.labels.get(pc,""),str(img.code.get(pc)),i,ocie,sp,depth)
                    for t,pc,i,ocie,sp,depth in c.timeline if t>=last_write-32]}
            print("CMP chronology witness "+json.dumps(witness),flush=True)
            assert top==c.get(0x88,2),("OCR1A register mismatch",witness)
            assert c.cy<top+1,("CTC before vector return",witness)
        max_cycles=max(max_cycles,c.cy)
        max_mask=max(max_mask,max((b-a for a,b in el.sl.lt.windows(c.timeline,c.cy)),default=0))
        states=[s for pin,s,t in c.edges if pin=="Z"]
        assert states in ([],[1,0]), (img.board,target,applied,states)
        assert not any(pin in ("X","Y","E0","E1") for pin,s,t in c.edges)
        for pin,state,t in c.edges:
            t+=epoch
            if pin=="DIR_Z":
                if last_rise is not None:
                    holds.append(t-last_rise)
                    assert t-last_rise>=4
                last_dir=t
                direction=1 if state else -1
            elif pin=="Z" and state:
                assert pending and direction==(1 if pending>0 else -1)
                level=next_level if direction==last_cmp_direction else 15
                level=max(level,16-abs(pending))
                if last_rise is not None:
                    gap=t-last_rise
                    assert gap>=(level+2)*3001, (img.board,pending,level,gap)
                    intervals.append(dict(level=level,gap=gap,pending=pending,direction=direction))
                if last_fall is not None:
                    lows.append(t-last_fall)
                    assert t-last_fall>=31
                if last_dir is not None:
                    setups.append(t-last_dir)
                    assert t-last_dir>=4
                last_rise=t
                next_level=max(0,level-1)
                last_cmp_direction=direction
                applied+=direction;pulses+=1
            elif pin=="Z":
                highs.append(t-last_rise)
                assert t-last_rise>=31
                last_fall=t
        if not pending:
            assert not states
            next_level=15;last_cmp_direction=0
        assert c.symget("Printer::zMotion",4,0,signed=True)==1000+applied
        assert c.symget("Printer::zMotion",4,4,signed=True)==1000
        assert c.symget("Printer::zMotion",4,16,signed=True)==applied
        if nominal_wait:
            next_wait=c.symget("stepperWait",4)
            assert top+1+next_wait>=nominal_wait
            if next_wait:
                assert top+1+next_wait==nominal_wait
        epoch+=top+1
        assert calls<15000

    target=sign*100
    publish(target)
    while pulses<40:
        invoke(target)
    assert next_level==0
    target=applied-sign*80
    publish(target)
    while applied!=target:
        invoke(target)
    assert intervals[-1]["level"]==15
    for _ in range(50):
        invoke(target)
    # Restart after a true idle, then return to the nominal origin.
    target=0
    publish(target)
    while applied!=target:
        invoke(target)
    assert intervals[-1]["level"]==15
    for _ in range(10):
        invoke(target)
    assert applied==0
    if cmp_deadline:
        assert service_only>0
    return dict(negative=negative,calls=calls,pulses=pulses,service_only=service_only,elapsed_ticks=epoch,
        max_cycles=max_cycles,max_raw_I_clear=max_mask,stack=0x21ff-c.minsp,
        min_gap=min(x["gap"] for x in intervals),
        max_lateness=max(x["gap"]-(x["level"]+2)*3001 for x in intervals),
        min_high=min(highs),min_low=min(lows),min_dir_setup=min(setups),
        min_dir_hold=min(holds),intervals=intervals)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--evidence",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--cmp-deadline",action="store_true")
    a=p.parse_args()
    spec=importlib.util.spec_from_file_location("energy",Path(__file__).with_name("current-direct-energy-linked.py"))
    el=importlib.util.module_from_spec(spec);spec.loader.exec_module(el)
    el.FAST_PROFILE=el.COMPACT=True
    mod=el.load_interpreter(a.evidence)
    result={"scope":__doc__,"boards":{}}
    with tempfile.TemporaryDirectory() as d:
        archive=Path(d)/"firmware.zip"
        result["candidate_sha"],meta=el.sl.evidence(a.evidence,archive)
        result["metadata"]=meta
        for board in el.sl.lt.BOARDS:
            img=mod.Image(archive,board)
            rows=[measure(mod,el,img,negative,a.cmp_deadline) for negative in (False,True)]
            result["boards"][board]=rows
            print(board,"CMP pulses",sum(x["pulses"] for x in rows),
                "vectors",sum(x["calls"] for x in rows),
                "min gap",min(x["min_gap"] for x in rows),
                "max cycles",max(x["max_cycles"] for x in rows),flush=True)
            a.out.write_text(json.dumps(result,indent=2)+"\n")


if __name__=="__main__":
    main()
