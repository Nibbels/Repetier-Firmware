#!/usr/bin/env python3
"""Chained linked Timer1 queue execution for the physical Z admission candidate.

Actual instruction and GPIO traces; isolated vector entries, no competing
interrupts or missed matches. Verify that every programmed TOP is reached
only after the modeled vector returns. Late/coalesced CTC events are tested
by the independent compare-phase clock replay, not hidden in this model.
"""
import argparse
import hashlib
import importlib.util
import itertools
import json
from pathlib import Path
import tempfile
from advance_arrival import ordered_budget


def expected(delta, total):
    p = max(delta)
    return [max(0, (total*d - (p//2 if axis < 3 else 0) + p-1)//p)
            for axis, d in enumerate(delta)]


def chain(mod, el, img, name, delta, rate, pack, negative, ratio, correction, advance, z_single=False, cmp_deadline=False,
          packing_override=None, distribution_expected=False, batch_limit=1, profile="cruise", prepared_cadence=None, dynamic_scale=False):
    remaining = max(delta)
    c, pc, move, errors, o = mod.setup(img, owner=1, delta=delta,
        rate=rate, n=pack, phase="accel" if profile=="ramp" else "cruise", advance=advance,
        ratio=ratio, zcor=correction, negative=negative, remaining=remaining)
    assert profile in ("cruise","ramp")
    if profile=="ramp":
        # Coherent warm start of a synthetic 100-slot accel/cruise/brake
        # profile; not a claim that the foreground planner generated it.
        start=rate//2
        assert start>=512 and remaining==100
        width=32 if start<8192 else 4096
        base=start//width*width
        upper,lower=16000000//base,16000000//(base+width)
        period=upper-(upper-lower)*(start%width)//width
        c.symput("StepExecutor::queuedRate",start,2)
        c.symput("StepExecutor::stepIntervalTicks",max(512,period),4)
        c.symput("StepExecutor::stepClocks",start,2,img.sizes["StepExecutor::stepClocks"]//2+8)
        c.put(move+80+o,40,4)
    assert o == -4 and img.sizes["PrintLine::queue"] == 2381
    if packing_override is not None:
        # Experimental control only: zero disables the legacy threshold
        # in the interpreter, not an accepted production configuration.
        assert packing_override in (0,3300,5000)
        if "StepExecutor::packingInterval_" in img.sizes:
            c.symput("StepExecutor::packingInterval_",packing_override,2)
        else:
            assert packing_override==3300, "fixed production image cannot override threshold"
    if distribution_expected:
        assert img.sizes["StepExecutor::distributedRemaining"] == 1
        assert img.sizes["StepExecutor::distributedPeriod"] == 2
        assert img.sizes["StepExecutor::distributedBatchLimit"] == 1
        assert 1<=batch_limit<=20
        c.symput("StepExecutor::distributedBatchLimit",batch_limit,1)
    if prepared_cadence is not None:
        physical, groups = prepared_cadence
        assert not distribution_expected and not delta[2] and pack==1
        assert 1<=physical and 1<=groups and physical*groups<=20
        assert img.sizes["StepExecutor::queuedCadence"]==4
        assert img.sizes["StepExecutor::queuedCadencePeriod"]==2
        # The four-byte legacy gain at StepProfile+18 has two zero high
        # bytes for every valid gain. Actual DWARF verifies the replacement.
        assert c.get(move+96+o,2)==0
        c.put(move+96+o,physical)
        c.put(move+97+o,groups)
        c.symput("StepExecutor::queuedCadence",0,4)
    if dynamic_scale:
        assert prepared_cadence and max(delta[:2])==remaining
        assert img.sizes["StepExecutor::queuedCadenceScale"]==2
    scale_closes=0
    initial_clock_steps=c.symget("StepExecutor::stepClocks",4,img.sizes["StepExecutor::stepClocks"]//2+4)
    cadence_costs={}
    # Read the actual returned nominal delay and correction deadline from
    # the linked call/return ABI. A reconstructed period*group alone would
    # miss a truncated/retry/finish path or compare splitting.
    successor=[]
    if prepared_cadence is not None:
        watched={pc:"queueDelay",img.find("StepExecutor::correctionDeadline()"):"correctionTop"}
        observedCalls=[];returned={}
        previous_boundary=c.boundary
        def boundary(pc_now):
            previous_boundary(pc_now)
            if observedCalls and observedCalls[-1][1]==pc_now and observedCalls[-1][2]==len(c.return_stack):
                key,_,_=observedCalls.pop()
                assert key not in returned,(img.board,key,returned)
                returned[key]=int.from_bytes(c.r[22:26],"little")
            if pc_now in watched:
                assert c.return_stack
                observedCalls.append((watched[pc_now],c.return_stack[-1],len(c.return_stack)-1))
        c.boundary=boundary
    assert [s for n,s in img.sizes.items() if "ZMotion::physicalClock_" in n] == [5]
    c.symput("motorWake",31,1,4)
    c.symput("motorWake",31,1,5)
    c.put(0x88,3000,2)
    c.mem[0x36]=0
    img.step_pins[(0x10b,1)]="DIR_Z"
    sign = -1 if negative else 1
    epoch=0
    done=0
    calls=deferred=truncated=service_only=0
    max_cycles=max_mask=own_cycles=split_slots=split_batches=0
    last_dir=last_z=last_fall=None
    z_direction=1 if c.mem[0x10b]&2 else -1
    z_net=0
    counts={pin:0 for pin in ("X","Y","Z","E0")}
    z_gaps=[]
    primary_edges=[]
    armed_periods=[]
    profile_publications=[]
    advance_publications=[]
    carry_pending=abs(c.symget("Printer::extrusionOutput",2,0,signed=True))
    primary_pin=("X","Y","Z","E0")[max(range(4),key=lambda i:delta[i])]
    dir_setup=[]
    dir_hold=[]
    high=[]
    low=[]
    while done < remaining:
        limit=remaining*(64 if cmp_deadline and rate<=1000 else 4)+128
        assert calls < limit, (img.board,name,done,calls)
        before=el.sl.lt.snapshot(c,move,errors,o)
        old_remaining=before["remaining"]
        nominal_wait=c.symget("stepperWait",4) if cmp_deadline else 0
        requested=c.symget("StepExecutor::stepsPerTimerCall")
        split_before=(c.symget("StepExecutor::distributedRemaining") if distribution_expected else 0)
        cursor_before=c.symget("StepExecutor::queuedCadence",4) if prepared_cadence else None
        if dynamic_scale:
            scale=(0,1536,768,1024)[(calls//3)%4]
            c.symput("Printer::digitCompensation",scale,2,img.sizes["Printer::digitCompensation"]-2)
            armed_scale=c.symget("StepExecutor::queuedCadenceScale",2)
        clock_before=c.symget("StepExecutor::stepClocks",4,img.sizes["StepExecutor::stepClocks"]//2+4)
        rate_before=c.symget("StepExecutor::queuedRate",2)
        top=c.get(0x88,2)
        c.cy=5
        c.sreg=0
        c.mem[0x6f]=2
        c.timer_live=True
        c.timeline=[];c.edges=[];c.calls=[];c.timer_writes=[]
        c.timer0_phase=0;c.timer0_reads=0;c.timer0_flag_cleared_at_wrap=0
        if prepared_cadence is not None:
            assert not observedCalls
            returned.clear()
        c.run(17*4)
        assert c.sp==0x21ff and not c.return_stack
        calls+=1
        own_cycles+=c.cy
        after=el.sl.lt.snapshot(c,move,errors,o)
        completed=old_remaining-after["remaining"]
        assert 0<=completed<=min(requested,old_remaining), (img.board,name,calls,completed,requested)
        if z_single and primary_pin=="Z":
            assert completed<=1 and c.symget("StepExecutor::stepsPerTimerCall")==1
        if split_before and not nominal_wait:
            assert completed==min(batch_limit,split_before,old_remaining),(img.board,name,split_before,completed)
            split_slots+=completed
            split_batches+=1
            split_after=c.symget("StepExecutor::distributedRemaining")
            if split_before>completed and after["remaining"]>0:
                assert split_after==split_before-completed,(img.board,name,split_before,split_after)
                # No logical-clock publication on a physical continuation.
                for key in ("step_clocks_bytes","base_interval","next_group"):
                    assert before[key]==after[key],(img.board,name,key)
                assert rate_before==c.symget("StepExecutor::queuedRate",2)
        if nominal_wait and distribution_expected:
            assert c.symget("StepExecutor::distributedRemaining")==split_before
        done+=completed
        if prepared_cadence is not None:
            cursor_after=c.symget("StepExecutor::queuedCadence",4)
            small, small_left, large_left, pending=cursor_after.to_bytes(4,"little")
            clock_after=c.symget("StepExecutor::stepClocks",4,img.sizes["StepExecutor::stepClocks"]//2+4)
            published=clock_after-clock_before
            assert clock_after-initial_clock_steps+pending==done,(img.board,name,done,cursor_after,clock_after)
            assert not pending or small_left or large_left
            assert requested<=physical and completed<=physical
            assert not completed or published or pending
            if nominal_wait or not completed:
                assert cursor_before==cursor_after
            if dynamic_scale:
                prior_small, prior_nsmall, prior_nlarge, prior_pending=cursor_before.to_bytes(4,"little")
                if completed and prior_small and scale!=armed_scale:
                    assert published==prior_pending+completed, (img.board,name,"scale prefix",published,prior_pending,completed)
                    if completed==requested and prior_nsmall+prior_nlarge>1 and after["remaining"]>0:
                        scale_closes+=1
                if completed and published and (small_left or large_left):
                    assert c.symget("StepExecutor::queuedCadenceScale",2)==scale
                    expected_period=after["base_interval"] if not scale else (after["base_interval"]*scale)>>10
                    assert c.symget("StepExecutor::queuedCadencePeriod",2)==expected_period
                if not completed:
                    assert c.symget("StepExecutor::queuedCadenceScale",2)==armed_scale
            if completed and not nominal_wait:
                kind="publication" if published else "regular"
                k=f"{kind}:{requested}"
                row=cadence_costs.setdefault(k,{"calls":0,"maxOwnCycles":0,"minOwnCycles":1<<31})
                row["calls"]+=1
                row["maxOwnCycles"]=max(row["maxOwnCycles"],c.cy)
                row["minOwnCycles"]=min(row["minOwnCycles"],c.cy)
                if not published:
                    assert before["step_clocks_bytes"]==after["step_clocks_bytes"]
                    assert before["base_interval"]==after["base_interval"]
                    assert rate_before==c.symget("StepExecutor::queuedRate",2)
            if published and after["remaining"]>0 and (small_left or large_left):
                # Newly armed horizon is bounded by the actual next phase.
                accel=c.get(move+76+o,4)
                decel=c.get(move+80+o,4)
                left=after["remaining"]
                if clock_after<accel: left=min(left,accel-clock_after)
                elif left>decel: left-=decel
                planned=small*small_left+(small+1)*large_left
                assert planned==min(left,physical*groups)
                assert small+(large_left!=0)<=physical
                assert after["next_group"]==(small if small_left else small+1)
        if before["step_clocks_bytes"]!=after["step_clocks_bytes"]:
            profile_publications.append([done,after["step_clocks_bytes"],after["base_interval"],after["next_group"],c.symget("StepExecutor::queuedRate",2),c.symget("Printer::extrusionOutput",2,2,signed=True)])
        if nominal_wait:
            service_only+=1
            assert not completed and all(pin in ("Z","DIR_Z") for pin,state,t in c.edges)
            # The physical correction ledger alone may change; nominal
            # geometry, Bresenham, E debt/lead, ECMP and profile are frozen.
            assert {k:v for k,v in before.items() if k!="z_bytes"}=={k:v for k,v in after.items() if k!="z_bytes"}, (img.board,name,"CMP subevent mutation")
        elif not completed:
            deferred+=1
            assert not c.edges, (img.board,name,"zero-slot GPIO")
            assert before==after, (img.board,name,"zero-slot state mutation",before,after)
        elif completed<min(requested,old_remaining,batch_limit if split_before else requested):
            truncated+=1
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
        if advance:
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
        if prepared_cadence is not None:
            assert not observedCalls,(img.board,name,observedCalls)
            if nominal_wait:
                assert "queueDelay" not in returned
                nominal_top=nominal_wait-1
                role="cmp-only"
            else:
                assert "queueDelay" in returned,(img.board,name,calls,returned)
                nominal_top=returned["queueDelay"]
                role=("retry" if not completed else "publication" if published else "regular")
            correction=returned.get("correctionTop",0)
            if nominal_wait or nominal_top>=3000:
                assert "correctionTop" in returned,(img.board,name,nominal_top,returned)
                requested_top=nominal_top if nominal_top<65280 else 32768
                if correction and correction<requested_top:requested_top=correction
            else:
                assert "correctionTop" not in returned
                requested_top=nominal_top
            next_wait=c.symget("stepperWait",4)
            assert top>=requested_top,(img.board,name,top,requested_top,returned)
            assert next_wait==max(0,nominal_top-top),(img.board,name,nominal_top,top,next_wait)
            successor.append(dict(role=role,requestedGroup=requested,completedGroup=completed,
                publishedSlots=published,rateBefore=rate_before,
                nextRate=c.symget("StepExecutor::queuedRate",2),nextGroup=after["next_group"],
                nextBasePeriod=after["base_interval"],nextArmedPeriod=c.symget("StepExecutor::queuedCadencePeriod",2),
                requestedNominalTop=nominal_top,correctionTop=correction,requestedFirstTop=requested_top,
                programmedTop=top,compareClamp=top-requested_top,nextWait=next_wait,ownCycles=c.cy,
                nominalSuccessorSlack=requested_top+1-c.cy,programmedSuccessorSlack=top+1-c.cy))
        max_cycles=max(max_cycles,c.cy)
        max_mask=max(max_mask,max((b-a for a,b in el.sl.lt.windows(c.timeline,c.cy)),default=0))
        if nominal_wait:
            next_wait=c.symget("stepperWait",4)
            assert top+1+next_wait>=nominal_wait
            if next_wait:
                assert top+1+next_wait==nominal_wait
        epoch+=top+1
    assert done==remaining
    for current,following in zip(successor,successor[1:]):
        current["successorRole"]=following["role"]
        current["successorActualGroup"]=following["completedGroup"]
    primary_gaps=[b-a for a,b in zip(primary_edges,primary_edges[1:])]
    return dict(primary_rise_count=len(primary_edges),primary_min_gap=min(primary_gaps,default=None),
        primary_max_gap=max(primary_gaps,default=None),
        primary_steps_per_second=(16000000*(len(primary_edges)-1)/(primary_edges[-1]-primary_edges[0]) if len(primary_edges)>1 else None),
        primary_gap_span_ticks=(primary_edges[-1]-primary_edges[0] if len(primary_edges)>1 else None),
        name=name,delta=delta,rate=rate,initial_pack=pack,negative=negative,profile=profile,
        logical_publications=len(profile_publications),
        logical_profile_sha256=hashlib.sha256(json.dumps(profile_publications,separators=(",",":")).encode()).hexdigest(),
        split_batches=split_batches,physical_batch_limit=batch_limit if distribution_expected else None,
        advanceArrival=ordered_budget(advance_publications,carry_pending) if advance else None,
        armed_gap_mean_abs_error=(sum(abs(g-p) for g,p in zip(primary_gaps,armed_periods[1:]))/len(primary_gaps) if primary_gaps else None),
        preparedCadence=prepared_cadence, cadenceCostSamples=cadence_costs,
        successorDeadlines=successor,
        dynamicScale=dynamic_scale, scalePrefixCloses=scale_closes,
        ratio=ratio,correction=correction,advance=advance,calls=calls,
        zero_slot_deferrals=deferred,service_only=service_only,truncated_packs=truncated,elapsed_ticks=epoch,
        max_cycles=max_cycles,max_raw_I_clear=max_mask,stack=0x21ff-c.minsp,
        own_cycles=own_cycles,split_slots=split_slots,
        own_fraction=own_cycles/epoch,requested_interval_ticks=16000000/rate,
        primary_gap_mean_abs_error=(sum(abs(g-16000000/rate) for g in primary_gaps)/len(primary_gaps) if primary_gaps and profile=="cruise" else None),
        counts=counts,z_net=z_net,z_min_gap=min(z_gaps,default=None),
        z_min_high=min(high,default=None),z_min_low=min(low,default=None),
        z_min_dir_setup=min(dir_setup,default=None),z_min_dir_hold=min(dir_hold,default=None))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--evidence",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--z-single",action="store_true")
    p.add_argument("--cmp-deadline",action="store_true")
    p.add_argument("--prepared-cadence",action="store_true",help="Exercise actual prepared queue cadence fields; not a policy admission")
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
            rows=[]
            cases=[(
                ("Z",(0,0,100,0),11520,0,0),
                ("Z-floor-stress",(0,0,100,0),31250,0,0),
                ("XYZ",(100,61,73,0),15238,0,0),
                ("XYZE",(100,61,73,23),15238,0.25,4),
                ("XYE-CMP",(100,61,0,23),15238,0.25,4))]
            # Flatten original case list and add genuinely slow XY profiles.
            cases=list(cases[0])
            if a.cmp_deadline:
                cases += [("XYE-slow",(100,61,0,23),1000,0.25,64),
                          ("XYE-long",(100,61,0,23),200,0.25,64),
                          ("XYE-long-reference",(100,61,0,23),200,0.25,0)]
            for name,delta,rate,ratio,correction in cases:
                for pack,negative,advance in itertools.product((1,) if rate<=1000 else (1,2,5,10),(False,True),
                    (False,True) if delta[3] else (False,)):
                    rows.append(chain(mod,el,img,name,delta,rate,pack,negative,ratio,correction,advance,a.z_single,a.cmp_deadline))
            if a.prepared_cadence:
                assert a.z_single and a.cmp_deadline
                for name,delta,ratio,correction,advance in (
                    ("prepared-X",(100,0,0,0),0,0,False),
                    ("prepared-XYE",(100,61,0,23),0,0,False),
                    ("prepared-XYE-Advance",(100,61,0,23),0,0,True),
                    ("prepared-XYE-CMP-ECMP-Advance",(100,61,0,23),0.25,4,True)):
                    for rate,negative,profile,plan in itertools.product(
                            (5000,15238),(False,True),("cruise","ramp"),((1,1),(1,4),(2,2),(3,2),(4,2))):
                        rows.append(chain(mod,el,img,name,delta,rate,1,negative,ratio,correction,
                            advance,True,True,profile=profile,prepared_cadence=plan))
                for name,delta,ratio,correction,advance in (
                    ("scale-X",(100,0,0,0),0,0,False),
                    ("scale-XYE-CMP-ECMP-Advance",(100,61,0,23),0.25,4,True)):
                    for negative,profile,plan in itertools.product((False,True),("cruise","ramp"),((1,4),(2,2),(4,2))):
                        rows.append(chain(mod,el,img,name,delta,15238,1,negative,ratio,correction,
                            advance,True,True,profile=profile,prepared_cadence=plan,dynamic_scale=True))
                assert sum(row["scalePrefixCloses"] for row in rows if row["dynamicScale"])>0
            result["boards"][board]=rows
            print(board,len(rows),"chained profiles",sum(r["calls"] for r in rows),"vectors",
                  sum(r["truncated_packs"] for r in rows),"truncated packs",
                  sum(r["zero_slot_deferrals"] for r in rows),"zero-slot retries",
                  "minimum Z rise spacing",min(r["z_min_gap"] for r in rows if r["z_min_gap"] is not None),
                  flush=True)
            a.out.write_text(json.dumps(result,indent=2)+"\n")


if __name__=="__main__":
    main()
