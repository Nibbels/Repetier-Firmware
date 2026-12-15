#!/usr/bin/env python3
"""Chained linked Timer1 distance-queue execution, including Z/CMP and Advance.

Actual instruction and GPIO traces; isolated vector entries, no competing
interrupts or missed matches. Nominal E debts are drained by serial actual
Compare-A vectors between isolated Timer1 entries; this is not a joint IRQ
schedule. Timer1 time metrics exclude inserted E service. Verify CTC chronology and every admitted energy
boundary. No legacy packing cursor, threshold, or time-domain queue clock.
"""
import printline_layout as pl
import argparse
import hashlib
import importlib.util
import itertools
import json
import math
from pathlib import Path
import tempfile
from advance_arrival import ordered_budget


def expected(delta, total):
    p = max(delta)
    return [max(0, (total*d - (p//2 if axis < 3 else 0) + p-1)//p)
            for axis, d in enumerate(delta)]


def boundary(before, left, maximum, acceleration, scale):
    """Independent wide integer energy/period reference."""
    drop=2*acceleration
    ceiling=maximum**2
    target=maximum*1024//scale if scale else maximum
    lo=max(0,before-drop)
    hi=min(ceiling,before+drop,drop*(left-1))
    assert lo<=hi
    end=max(lo,min(hi,target**2))
    denom=math.isqrt(before)+math.isqrt(end)
    if denom:
        period=(32000000+denom-1)//denom
    else:
        peak=math.isqrt(min(ceiling,acceleration))
        numerator=32000000*(scale or 1024)
        den=maximum*1024
        period=max((32000000+peak-1)//peak,(numerator+den-1)//den)
    return end,period


def chain(mod,el,img,name,delta,rate,negative,ratio,correction,advance,
          profile="rest",dynamic_scale=False,static_scale=0):
    remaining=max(delta)
    c,pc,move,errors,o=mod.setup(img,owner=1,delta=delta,rate=rate,n=1,
        phase="cruise",advance=advance,ratio=ratio,zcor=correction,
        negative=negative,remaining=remaining)
    assert o == pl.SLOT_SIZE-103 and img.sizes["PrintLine::queue"]==pl.QUEUE_SIZE
    assert "StepExecutor::stepsPerTimerCall" not in img.sizes
    assert img.sizes["StepExecutor::stepClocks"]==22
    assert [s for n,s in img.sizes.items() if "ZMotion::physicalClock_" in n]==[5]
    clock=img.addr("StepExecutor::stepClocks")+11
    acceleration=228570
    drop=2*acceleration
    horizon=(rate**2+drop-1)//drop
    assert profile in ("rest","warm")
    entry=0 if profile=="rest" else min((rate//2)**2,drop*remaining)
    c.put(move+pl.ACCELERATION,acceleration,4)
    c.put(clock,entry,4);c.put(clock+4,horizon,4)
    c.put(clock+8,math.isqrt(entry),2);c.put(clock+10,0)
    c.symput("StepExecutor::queuedRate",math.isqrt(entry),2)
    c.symput("StepExecutor::queuedCadenceScale",65535,2)
    c.symput("Printer::digitCompensation",static_scale,2,21)
    c.symput("stepperWait",0,4)
    c.symput("motorWake",31,1,4);c.symput("motorWake",31,1,5)
    # Seed a published active slot, then execute the actual arm. The
    # first compare has no preceding physical edge in this isolated
    # carry-in fixture. Subsequent compares are all actual Timer1 output.
    initial_scale=static_scale if max(range(4),key=lambda i:delta[i])<=1 else 0
    armed,period=boundary(entry,remaining,rate,acceleration,initial_scale)
    c.setpair(24,move);c.sreg=128
    c.run(img.symbols["StepExecutor::armQueuedEnergy(PrintLine&)"])
    assert int.from_bytes(c.r[22:26],"little")==period
    assert c.get(clock,4)==armed and c.get(clock+8,2)==math.isqrt(armed)
    assert not c.edges and c.sp==0x21ff
    c.put(0x88,3000,2);c.mem[0x36]=0
    img.step_pins[(0x10b,1)]="DIR_Z"
    sign=-1 if negative else 1
    epoch=done=calls=deferred=service_only=scale_changes=0
    max_cycles=max_mask=own_cycles=0
    last_dir=last_z=last_fall=None
    z_direction=1 if c.mem[0x10b]&2 else -1
    z_net=0
    counts={pin:0 for pin in ("X","Y","Z","E0")}
    z_gaps=[];primary_edges=[];armed_periods=[];profile_publications=[]
    advance_publications=[];successor=[];dir_setup=[];dir_hold=[];high=[];low=[]
    carry_pending=abs(c.symget("Printer::extrusionOutput",2,0,signed=True))
    common_e=img.sizes["Printer::extrusionOutput"]==17
    e_services=e_cycles=0
    def drain_nominal():
        nonlocal e_services,e_cycles
        # Preserve the just-executed T1 trace for its independent chronology.
        attrs=("timeline","edges","calls","timer_writes","cy","timer_live",
               "timer0_phase","timer0_prescaler_phase","timer0_counter_samples",
               "timer0_reads","timer0_flag_cleared_at_wrap","sreg")
        saved={a:getattr(c,a) for a in attrs}
        local=0
        while c.mem[0x6e]&2:
            before=c.symget("Printer::extrusionOutput",2,0,signed=True)
            c.timeline=[];c.edges=[];c.calls=[];c.timer_writes=[]
            c.cy=5;c.sreg=0;c.timer_live=False
            c.timer0_phase=c.get(0x47);c.timer0_prescaler_phase=0
            c.timer0_counter_samples=[];c.timer0_reads=0;c.timer0_flag_cleared_at_wrap=0
            c.mem[0x35]&=~2
            c.run(21*4)
            assert c.sp==0x21ff and not c.return_stack
            after=c.symget("Printer::extrusionOutput",2,0,signed=True)
            assert after in (before,before-sign)
            assert not any(pin in ("X","Y","Z","E1") for pin,state,t in c.edges)
            e=[state for pin,state,t in c.edges if pin=="E0"]
            assert e==([1,0] if before!=after else [])
            counts["E0"]+=len(e)//2
            e_services+=1;e_cycles+=c.cy;local+=1
            assert local<=6,(img.board,name,before,after,local)
        assert c.symget("Printer::extrusionOutput",2,0,signed=True)==0
        for a,v in saved.items():setattr(c,a,v)
    primary_axis=max(range(4),key=lambda i:delta[i])
    primary_pin=("X","Y","Z","E0")[primary_axis]
    armed_scale=cached_scale=initial_scale
    held_changes=0
    def check_cache():
        assert c.symget("StepExecutor::queuedCadenceScale",2)==cached_scale
        expected_rate=rate*1024//cached_scale if cached_scale else rate
        assert c.symget("StepExecutor::queuedCadencePeriod",2)==expected_rate
    check_cache()
    watched={pc:"queueDelay",img.find("StepExecutor::correctionDeadline()"):"correctionTop"}
    observedCalls=[];returned={}
    previous_boundary=c.boundary
    def trace_boundary(pc_now):
        previous_boundary(pc_now)
        if observedCalls and observedCalls[-1][1]==pc_now and observedCalls[-1][2]==len(c.return_stack):
            key,_,_=observedCalls.pop()
            assert key not in returned,(img.board,key,returned)
            returned[key]=int.from_bytes(c.r[22:26],"little")
        if pc_now in watched:
            assert c.return_stack
            observedCalls.append((watched[pc_now],c.return_stack[-1],len(c.return_stack)-1))
    c.boundary=trace_boundary
    # At the slow boundary test every actual compare, not just the first
    # and last. With no pending correction, all long chunks are 32768 TOP.
    max_calls=remaining*(640000000//32769+256)+256 if rate==1 else remaining*256+256
    while done<remaining:
        assert calls<max_calls,(img.board,name,done,calls)
        before=el.sl.lt.snapshot(c,move,errors,o)
        old_remaining=before["remaining"]
        nominal_wait=c.symget("stepperWait",4)
        scale=(0,20480,2048,1024)[(calls//3)%4] if dynamic_scale else static_scale
        c.symput("Printer::digitCompensation",scale,2,21)
        applied=scale if primary_axis<=1 else 0
        rate_before=c.symget("StepExecutor::queuedRate",2)
        assert before["next_group"]==1 and before["base_interval"]==period
        assert c.get(clock,4)==armed and c.get(clock+8,2)==math.isqrt(armed)
        top=c.get(0x88,2)
        c.cy=5;c.sreg=0;c.mem[0x6f]=2;c.timer_live=True
        c.timeline=[];c.edges=[];c.calls=[];c.timer_writes=[]
        c.timer0_phase=0;c.timer0_reads=0;c.timer0_flag_cleared_at_wrap=0
        assert not observedCalls
        returned.clear()
        c.run(17*4)
        assert c.sp==0x21ff and not c.return_stack
        calls+=1;own_cycles+=c.cy
        after=el.sl.lt.snapshot(c,move,errors,o)
        completed=old_remaining-after["remaining"]
        assert completed in (0,1) and after["next_group"]==1
        done+=completed
        if nominal_wait:
            service_only+=1
            assert not completed and all(pin in ("Z","DIR_Z") for pin,state,t in c.edges)
            assert {k:v for k,v in before.items() if k!="z_bytes"}=={k:v for k,v in after.items() if k!="z_bytes"},(img.board,name,"CMP subevent mutation")
        elif not completed:
            deferred+=1
            assert not c.edges,(img.board,name,"zero-slot GPIO")
            assert before==after,(img.board,name,"zero-slot state mutation",before,after)
        else:
            assert c.symget("StepExecutor::queuedRate",2)==(math.isqrt(armed) if after["remaining"] else 0)
            if after["remaining"]:
                # In this single-leg fixture the reserved exit is zero.
                # The previous cap forces the next step when the smallest
                # reachable energy equals the next cap. Derive this from
                # the wide oracle only, independently of the linked latch.
                left=after["remaining"]
                if left<horizon and armed==drop*left:
                    held_changes+=cached_scale!=applied
                else:
                    cached_scale=applied
                armed,period=boundary(armed,left,rate,acceleration,applied)
                assert c.get(clock,4)==armed and c.get(clock+8,2)==math.isqrt(armed)
                assert c.get(clock+4,4)==horizon and c.get(clock+10)==0
                assert after["base_interval"]==period
                scale_changes+=applied!=armed_scale
                armed_scale=applied
            else:
                assert armed==0 and c.get(clock,4)==0
            profile_publications.append([done,after["step_clocks_bytes"],after["base_interval"],
                c.symget("StepExecutor::queuedRate",2),c.symget("Printer::extrusionOutput",2,2,signed=True)])
        if not completed:
            assert c.symget("StepExecutor::queuedRate",2)==rate_before
        check_cache()
        wanted=expected(delta,done)
        for axis,n in enumerate(wanted):
            initial=max(delta)//2 if axis<3 else 0
            assert after["errors"][axis]==initial-done*delta[axis]+n*max(delta)
        for pin in counts:
            edges=[(s,t) for pn,s,t in c.edges if pn==pin]
            assert [s for s,t in edges]==[1,0]*(len(edges)//2)
            counts[pin]+=len(edges)//2
        for pin,state,t in c.edges:
            t+=epoch
            if pin==primary_pin and state:
                primary_edges.append(t)
                armed_periods.append(before["base_interval"])
            if pin=="DIR_Z":
                if last_z is not None:
                    dir_hold.append(t-last_z)
                    assert t-last_z>=4
                last_dir=t
                z_direction=1 if state else -1
            elif pin=="Z" and state:
                if last_z is not None:
                    z_gaps.append(t-last_z)
                    assert t-last_z>=512, (img.board,name,"physical Z floor",t-last_z)
                if last_fall is not None:
                    low.append(t-last_fall)
                    assert t-last_fall>=31
                if last_dir is not None:
                    dir_setup.append(t-last_dir)
                    assert t-last_dir>=4
                last_z=t
                z_net+=z_direction
            elif pin=="Z":
                assert last_z is not None
                high.append(t-last_z)
                assert t-last_z>=31
                last_fall=t
        for axis,pin in enumerate(("X","Y")):
            assert counts[pin]==wanted[axis]
            assert c.symget("Printer::xyMotion",4,axis*4,signed=True)==1000+sign*wanted[axis]
            assert c.symget("Printer::xyMotion",4,8+axis*4,signed=True)==1000+sign*wanted[axis]
        z_motor=c.symget("Printer::zMotion",4,0,signed=True)-1000
        z_nominal=c.symget("Printer::zMotion",4,4,signed=True)-1000
        z_applied=c.symget("Printer::zMotion",4,16,signed=True)
        assert z_motor==z_net==z_nominal+z_applied
        assert z_nominal==sign*wanted[2]
        extra=(wanted[3]//4 if not negative else (wanted[3]+3)//4) if ratio else 0
        if common_e and not advance:
            assert not any(pin.startswith("E") for pin,state,t in c.edges)
            assert c.symget("Printer::extrusionOutput",2,2,signed=True)==0
            drain_nominal()
            assert counts["E0"]==wanted[3]+extra
        elif advance:
            assert not counts["E0"]
            pending=c.symget("Printer::extrusionOutput",2,0,signed=True)
            lead=c.symget("Printer::extrusionOutput",2,2,signed=True)
            assert pending-lead==sign*(wanted[3]+extra)
            # On this active-owner isolated chain all base/extra +/-1
            # publications precede the single optional lead change.
            # No test-side service occurs; q isolates base work exactly.
            old=bytes.fromhex(before["e_output_bytes"])
            old_pending=int.from_bytes(old[:2],"little",signed=True)
            old_lead=int.from_bytes(old[2:4],"little",signed=True)
            base=(pending-lead)-(old_pending-old_lead)
            assert base*sign>=0
            if base:
                advance_publications.append((base,abs(base)))
            if lead!=old_lead:
                advance_publications.append((lead-old_lead,1))
        else:
            assert counts["E0"]==wanted[3]+extra
        # The archived instruction interpreter has no actual compare flag.
        # Explicitly reject a trace if a CTC match could have occurred in
        # this invocation, including before the initial 61000 sentinel.
        high_byte=top>>8
        for t,addr,value in c.timer_writes:
            if addr==0x89:
                assert t<top+1, (img.board,name,"compare before TOP high write",top,t)
                high_byte=value
            elif addr==0x88:
                assert t<top+1, (img.board,name,"compare before TOP commit",top,t)
                top=(high_byte<<8)|value
                assert t<=top, (img.board,name,"TOP below current phase",top,t)
        assert top==c.get(0x88,2)
        assert c.cy<top+1, (img.board,name,"compare before vector return",c.cy,top)
        assert not observedCalls,(img.board,name,observedCalls)
        if nominal_wait:
            assert "queueDelay" not in returned
            nominal_top=nominal_wait-1
            role="cmp-only"
        else:
            assert "queueDelay" in returned,(img.board,name,calls,returned)
            nominal_top=returned["queueDelay"]
            role="slot" if completed else "retry"
        correction_top=returned.get("correctionTop",0)
        if nominal_wait or nominal_top>=3000:
            assert "correctionTop" in returned,(img.board,name,nominal_top,returned)
            requested_top=nominal_top if nominal_top<65280 else 32768
            if correction_top and correction_top<requested_top:requested_top=correction_top
        else:
            assert "correctionTop" not in returned
            requested_top=nominal_top
        next_wait=c.symget("stepperWait",4)
        assert top>=requested_top,(img.board,name,top,requested_top,returned)
        assert next_wait==max(0,nominal_top-top),(img.board,name,nominal_top,top,next_wait)
        # Keep all ordinary traces; compress only the long-wait trace.
        # Every omitted compare still executed and passed all checks above.
        if rate!=1 or calls<=4 or completed or not next_wait:
            successor.append(dict(role=role,completedSlots=completed,rateBefore=rate_before,
            nextRate=c.symget("StepExecutor::queuedRate",2),nextBasePeriod=after["base_interval"],
            requestedNominalTop=nominal_top,correctionTop=correction_top,
            requestedFirstTop=requested_top,programmedTop=top,compareClamp=top-requested_top,
            nextWait=next_wait,ownCycles=c.cy,nominalSuccessorSlack=requested_top+1-c.cy,
            programmedSuccessorSlack=top+1-c.cy))
        max_cycles=max(max_cycles,c.cy)
        max_mask=max(max_mask,max((b-a for a,b in el.sl.lt.windows(c.timeline,c.cy)),default=0))
        if nominal_wait:
            assert top+1+next_wait>=nominal_wait
            if next_wait:assert top+1+next_wait==nominal_wait
        epoch+=top+1
    assert done==remaining
    assert len(primary_edges)==remaining
    gaps=[b-a for a,b in zip(primary_edges,primary_edges[1:])]
    assert all(g>=p for g,p in zip(gaps,armed_periods[1:])),(img.board,name,"short armed primary gap")
    return dict(name=name,delta=delta,rate=rate,negative=negative,profile=profile,
        dynamicScale=dynamic_scale,staticScale=static_scale,scaleChanges=scale_changes,
        brakingSlotsWithDifferentScale=held_changes,ratio=ratio,correction=correction,
        advance=advance,calls=calls,zero_slot_deferrals=deferred,service_only=service_only,
        serialNominalEServices=e_services,serialNominalECycles=e_cycles,
        elapsed_ticks=epoch,max_cycles=max_cycles,max_raw_I_clear=max_mask,stack=0x21ff-c.minsp,
        own_cycles=own_cycles,own_fraction=own_cycles/epoch,counts=counts,z_net=z_net,
        primary_rise_count=len(primary_edges),primary_min_gap=min(gaps,default=None),
        primary_max_gap=max(gaps,default=None),
        primary_steps_per_second=(16000000*(len(primary_edges)-1)/(primary_edges[-1]-primary_edges[0])),
        logical_publications=len(profile_publications),
        logical_profile_sha256=hashlib.sha256(json.dumps(profile_publications,separators=(",",":")).encode()).hexdigest(),
        advanceArrival=ordered_budget(advance_publications,carry_pending,36 if common_e else 15) if advance else None,
        successorDeadlines=successor,z_min_gap=min(z_gaps,default=None),z_min_high=min(high,default=None),
        z_min_low=min(low,default=None),z_min_dir_setup=min(dir_setup,default=None),
        z_min_dir_hold=min(dir_hold,default=None))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--evidence",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    # These three historical command-line flags are accepted solely to
    # preserve the canonical workflow invocation. The physical Z floor,
    # CTC deadline and energy publication checks are now unconditional.
    p.add_argument("--z-single",action="store_true")
    p.add_argument("--cmp-deadline",action="store_true")
    p.add_argument("--prepared-cadence",action="store_true",help=argparse.SUPPRESS)
    a=p.parse_args()
    spec=importlib.util.spec_from_file_location("energy",Path(__file__).with_name("current-direct-energy-linked.py"))
    el=importlib.util.module_from_spec(spec);spec.loader.exec_module(el)
    el.FAST_PROFILE=el.COMPACT=el.QUEUE_ENERGY=True
    mod=el.load_interpreter(a.evidence)
    result={"scope":__doc__,"boards":{}}
    with tempfile.TemporaryDirectory() as d:
        archive=Path(d)/"firmware.zip"
        result["candidate_sha"],result["metadata"]=el.sl.evidence(a.evidence,archive)
        cases=[
            ("Z",(0,0,100,0),11520,0,0),
            ("Z-floor-stress",(0,0,100,0),31250,0,0),
            ("XYZ",(100,61,73,0),15238,0,0),
            ("XYZE",(100,61,73,23),15238,0.25,4),
            ("XYE-CMP",(100,61,0,23),15238,0.25,4),
            ("XYE-slow",(100,61,0,23),1000,0.25,64),
            ("XYE-long",(100,61,0,23),200,0.25,64),
            ("XYE-long-reference",(100,61,0,23),200,0.25,0),
            ("X",(100,0,0,0),5000,0,0)]
        for board in el.sl.lt.BOARDS:
            img=mod.Image(archive,board)
            rows=[]
            for name,delta,rate,ratio,correction in cases:
                for negative,advance,profile in itertools.product((False,True),
                    (False,True) if delta[3] else (False,),("rest","warm")):
                    rows.append(chain(mod,el,img,name,delta,rate,negative,ratio,correction,advance,profile))
            for name,delta,ratio,correction,advance in (
                    ("scale-X",(100,0,0,0),0,0,False),
                    ("scale-XYE-CMP-ECMP-Advance",(100,61,0,23),0.25,4,True)):
                for negative,profile in itertools.product((False,True),("rest","warm")):
                    rows.append(chain(mod,el,img,name,delta,15238,negative,ratio,correction,advance,profile,True))
            # Full, isolated linked execution at the newly admitted minimum.
            # Three ordinary slots; two reduced slots yield a complete
            # 640e6-cycle rising-edge-to-rising-edge wait on every board.
            for name,delta,scale in (("one-step-per-second",(3,0,0,0),0),
                                     ("sub-unit-40s",(2,0,0,0),20480)):
                slow=chain(mod,el,img,name,delta,1,False,0,0,False,static_scale=scale)
                assert slow["primary_rise_count"]==delta[0]
                assert slow["primary_min_gap"]>=(640000000 if scale else 16000000)
                assert slow["service_only"]>=(19000 if scale else 1000)
                rows.append(slow)
            assert sum(r["scaleChanges"] for r in rows)>0
            assert all(r["brakingSlotsWithDifferentScale"]>0 for r in rows if r["dynamicScale"])
            assert sum(r["service_only"] for r in rows)>0
            result["boards"][board]=rows
            print(board,len(rows),"chained profiles",sum(r["calls"] for r in rows),"vectors",
                sum(r["zero_slot_deferrals"] for r in rows),"zero-slot retries",
                "minimum Z rise spacing",min(r["z_min_gap"] for r in rows if r["z_min_gap"] is not None),flush=True)
            a.out.write_text(json.dumps(result,indent=2)+"\n")


if __name__=="__main__":
    main()
