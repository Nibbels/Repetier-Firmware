#!/usr/bin/env python3
"""Actual linked Timer1 admission and Timer0 Advance service at debt limits.

Serial vector entries on the same AVR image/state; not concurrent IRQ timing.
Carry-in states deliberately exercise the entire signed admission envelope.
No fabricated service credits, no step debt mutation by the test after setup.
"""
import printline_layout as pl
import argparse
from concurrent.futures import ProcessPoolExecutor
import importlib.util
import itertools
import json
import math
import multiprocessing
import os
from pathlib import Path
import tempfile
import time
from advance_arrival import projected_lead
from advance_chain_linked import replay_chains
from nested_e_linked import (replay_nested, replay_initial_timer_phase,
                             replay_nested_rx, replay_rx_controls, replay_joint_peripherals,
                             replay_joint_foreground, replay_joint_dms, replay_joint_tx, replay_joint_commands, replay_joint_planner, replay_joint_planner_extrusion,
                             replay_joint_sustained_rx)
from ecmp_float_linked import replay_ecmp_math
from ecmp_rounding_proof import review_ecmp_rounding
from timer0_compare import serial_e_deadline
from reset_replay import replay_reset_start

OUTPUT = "Printer::extrusionOutput"

def debt(c):
    return c.symget(OUTPUT,2,0,signed=True)-c.symget(OUTPUT,2,2,signed=True)

def vector(c,number):
    c.timeline=[];c.edges=[];c.calls=[];c.timer_writes=[]
    c.cy=5;c.sreg=0
    c.timer_live=number==17
    c.timer0_phase=c.get(0x47) if number==21 else 0
    c.timer0_reads=0;c.timer0_flag_cleared_at_wrap=0
    if number==17:
        c.mem[0x6f]=2
        c.mem[0x36]=0
    else:
        assert c.mem[0x6e]&2
        c.mem[0x35]&=~2
    c.run(number*4)
    assert c.sp==0x21ff and not c.return_stack
    assert -32767<=debt(c)<=16384
    lead=c.symget(OUTPUT,2,2,signed=True)
    assert 0<=lead<=16383
    return c.cy

def fixture(mod,el,img,negative,q,lead,reverse,tool=0,rate=10000,ratio=1,e_steps=100):
    c,pc,move,errors,o=mod.setup(img,owner=1,delta=(100,61,0,e_steps),
        rate=rate,n=1,phase="cruise",advance=True,ratio=ratio,zcor=0,
        negative=negative,remaining=100,tool=tool)
    assert o == pl.SLOT_SIZE-103 and img.sizes["PrintLine::queue"]==pl.QUEUE_SIZE
    assert img.sizes[OUTPUT]==17
    sign=-1 if negative else 1
    c.symput("motorWake",31,1,4);c.symput("motorWake",31,1,5)
    c.put(move+pl.ADVANCE,16384,2)
    c.symput(OUTPUT,q+lead,2,0);c.symput(OUTPUT,lead,2,2)
    c.symput(OUTPUT,-sign if reverse else sign,1,13)
    c.symput(OUTPUT,0,4,9) # already due carry-in
    c.mem[0x6e]=7
    accel=228570;drop=2*accel;maximum=rate
    assert rate>=1000
    clock=img.addr("StepExecutor::stepClocks")+11
    c.put(move+pl.ACCELERATION,accel,4)
    c.put(clock,1000000,4);c.put(clock+4,(maximum**2+drop-1)//drop,4)
    c.put(clock+8,1000,2);c.put(clock+10,0)
    c.symput("StepExecutor::queuedRate",1000,2)
    c.symput("StepExecutor::queuedCadenceScale",65535,2)
    c.symput("Printer::digitCompensation",0,2,21)
    c.symput("stepperWait",0,4)
    c.setpair(24,move);c.sreg=128
    c.run(img.symbols["StepExecutor::armQueuedEnergy(PrintLine&)"])
    first=min(1000000+drop,rate*rate)
    assert c.get(clock,4)==first and c.get(clock+8,2)==math.isqrt(first)
    assert debt(c)==q and c.symget(OUTPUT,2,2,signed=True)==lead
    assert not c.edges and c.sp==0x21ff
    c.put(0x88,3000,2)
    return c,move,errors,o

def trial(mod,el,img,negative,lead,reverse,prefix,resume):
    sign=-1 if negative else 1
    # Carry-in debt permits either two complete individual slots or none.
    # A third compare must reject the entire E+ECMP+XYZ transaction.
    amount=sign+mod.ecmp_sign(img.board,sign)
    boundary=-32766 if negative else 16384
    initial_q=boundary-2*amount if prefix else (-32766 if negative else 16383)
    c,move,errors,o=fixture(mod,el,img,negative,initial_q,lead,reverse)
    snap=lambda:el.sl.lt.snapshot(c,move,errors,o)
    initial_cycles=0
    if resume:
        before=snap()
        # Model return from a direct-owned interval. The actual re-arm
        # must discard the old queue arm and release lead, not base debt.
        c.symput("StepExecutor::directionOwner",255)
        initial_cycles+=vector(c,17)
        after=snap()
        for key in ("remaining","errors","ecmp_bytes","xy_bytes","z_bytes"):
            assert before[key]==after[key],(img.board,key,before,after)
        assert not any(p in ("X","Y","Z","E0","E1") for p,s,t in c.edges)
        assert debt(c)==initial_q and c.symget(OUTPUT,2,2,signed=True)==0
        assert c.symget("StepExecutor::queuedRate",2)==0
        clock=img.addr("StepExecutor::stepClocks")+11
        assert c.get(clock,4)==457140 and c.get(clock+8,2)==math.isqrt(457140)
        assert c.get(clock+10)==0
    done=0
    for _ in range(2 if prefix else 0):
        before=snap()
        initial_cycles+=vector(c,17)
        after=snap()
        assert before["remaining"]-after["remaining"]==1
        assert debt(c)==initial_q+amount*(done+1)
        assert not any(p.startswith("E") for p,s,t in c.edges)
        assert sum(p=="X" and s for p,s,t in c.edges)==1
        expected_y=((done+1)*61+49)//100-(done*61+49)//100
        assert sum(p=="Y" and s for p,s,t in c.edges)==expected_y
        done+=1
    # Reject at the exact debt boundary. No future arm is consumed,
    # no geometry, ECMP, position, lead or energy state changes.
    before=snap()
    initial_cycles+=vector(c,17)
    after=snap()
    assert before==after,(img.board,negative,lead,reverse,prefix,resume,before,after)
    assert not c.edges
    q=debt(c)
    assert q==initial_q+amount*done
    # Opposite direction needs one alignment compare, then an E pulse.
    # Execute every service on the exact linked ISR, retaining state.
    services=0;service_cycles=0
    while (q > 16382 if not negative else q < -32765):
        old=q
        service_cycles+=vector(c,21);services+=1
        q=debt(c)
        assert q in (old,old-sign)
        assert sum(p=="E0" and s for p,s,t in c.edges)==int(q!=old)
        assert services<=4,(img.board,q,negative,reverse)
    assert services>=1
    old=snap()
    retry_cycles=vector(c,17)
    now=snap()
    delivered=old["remaining"]-now["remaining"]
    assert delivered==1,(img.board,negative,lead,reverse,prefix,resume)
    assert debt(c)==q+amount
    assert not any(p.startswith("E") for p,s,t in c.edges)
    assert sum(p=="X" and s for p,s,t in c.edges)==1
    return dict(negative=negative,lead=lead,reverse=reverse,prefix=prefix,resume=resume,
                initial_q=initial_q,prefix_slots=done,services=services,retry_slots=delivered,
                initial_cycles=initial_cycles,service_cycles=service_cycles,retry_cycles=retry_cycles)


def physical_trial(mod,el,img,negative,advance,interval,late,tool=0):
    """Actual T1 publication and serial T0 GPIO execution with wall timestamps.

    Each publication drains before the next unless Advance holds a
    direction-mismatch singleton, which requires a second T1 slot.
    This is an isolated output chronology, not a simultaneous IRQ schedule.
    No software test-side publication of individual pulses.
    """
    c,move,errors,o=fixture(mod,el,img,negative,0,0,False,tool)
    assert img.sizes[OUTPUT]==17
    sign=-1 if negative else 1
    c.put(move+pl.ADVANCE,0,2) # no pressure lead in this calibrated pulse test
    c.symput(OUTPUT,int(advance),1,15)
    c.symput(OUTPUT,interval,4,5)
    c.symput(OUTPUT,interval,4,9)
    c.symput(OUTPUT,0,1,13)
    c.mem[0x6e]=5
    # E0 DIR=PA6, E1 DIR=PC3; EXT0_INVERSE=false, EXT1_INVERSE=true.
    # Seed the opposite pin level so an actual direction transition is required.
    dir_addr,dir_bit=(0x22,6) if tool==0 else (0x28,3)
    level=int((not negative) != bool(tool))
    c.mem[dir_addr]=(c.mem[dir_addr]&~(1<<dir_bit))|((1-level)<<dir_bit)
    old_pins=dict(img.step_pins)
    img.step_pins[(dir_addr,dir_bit)]="E-DIR"
    pin="E"+str(tool)
    def run_at(number,epoch):
        c.timeline=[];c.edges=[];c.calls=[];c.timer_writes=[]
        c.timer0_counter_samples=[];c.cy=5;c.sreg=0
        c.timer_live=number==17
        c.timer0_phase=(epoch//64)&255
        c.timer0_prescaler_phase=epoch%64
        c.timer0_reads=0;c.timer0_flag_cleared_at_wrap=0
        if number==17:
            c.mem[0x6f]=2;c.mem[0x36]=0
        else:
            assert c.mem[0x6e]&2
            c.mem[0x35]&=~2
        prior_mask, prior_ocr = c.mem[0x6e], c.mem[0x47]
        c.run(number*4)
        assert c.sp==0x21ff and not c.return_stack
        return serial_e_deadline(c, number, epoch, prior_mask, prior_ocr, None)

    # Without a reverse ECMP extra, exercise two real nominal slots.
    # Preserve the physical pair and both cooldown checks in every case.
    amount=sign+mod.ecmp_sign(img.board,sign)
    slots=2//abs(amount)
    end=-1; rises=[];falls=[];services=0;worst=0;dir_at=None
    due=None;published=0
    while due is not None or published<slots:
        if due is None:
            epoch=end+1
            old=el.sl.lt.snapshot(c,move,errors,o)
            pending=c.symget(OUTPUT,2,0,signed=True)
            assert pending==(sign if advance and published else 0)
            due=run_at(17,epoch)
            published+=1;end=epoch+c.cy
            now=el.sl.lt.snapshot(c,move,errors,o)
            assert old["remaining"]-now["remaining"]==1
            assert not any(name.startswith("E") for name,state,t in c.edges)
            assert c.symget(OUTPUT,2,0,signed=True)==pending+amount
            assert (due is None)==(advance and published<slots)
            continue
        # The foreground is an ideal NOP stream, including the required
        # single resumed instruction after the preceding top-level RETI.
        epoch=max(end+1,due)+late
        before=c.symget(OUTPUT,2,0,signed=True)
        due=run_at(21,epoch)
        after=c.symget(OUTPUT,2,0,signed=True)
        ep=[(state,epoch+t) for name,state,t in c.edges if name==pin]
        assert not any(name in ("X","Y","Z","E"+str(1-tool)) for name,state,t in c.edges)
        for name,state,t in c.edges:
            if name=="E-DIR":
                assert state==level and dir_at is None
                dir_at=epoch+t
        if ep:
            assert dir_at is not None and ep[0][1]-dir_at>=40*64
            assert (c.mem[dir_addr]>>dir_bit)&1==level
        assert [state for state,t in ep]==([1,0] if before!=after else [])
        if ep:
            assert after==before-sign
            rises.append(ep[0][1]);falls.append(ep[1][1])
            assert falls[-1]-rises[-1]>=31
        if c.timer0_counter_samples:
            sample=c.timer0_counter_samples[0][0]
            worst=max(worst,max(t-sample for t,a,v in c.timer_writes if a==0x35 and v==2))
        services+=1;end=epoch+c.cy
        assert services<=3*((interval+253)//254)+4
    assert len(rises)==2 and len(falls)==2
    assert rises[1]-rises[0]>=interval*64
    assert rises[1]-falls[0]>=31
    assert end-rises[-1]>=interval*64
    assert c.symget(OUTPUT,2,0,signed=True)==0
    img.step_pins=old_pins
    return dict(tool=tool,negative=negative,advance=advance,intervalTicks=interval,lateCycles=late,
        services=services,physicalPulses=len(rises),riseGapCycles=rises[1]-rises[0],
        minimumHighCycles=min(f-r for r,f in zip(rises,falls)),
        finalCooldownCycles=end-rises[-1],sampleToClearCycles=worst,
        directionSetupCycles=rises[0]-dir_at)

def joint_serial_trial(mod,el,img,negative,advance,rate,ratio,late,e_steps=100,
                       gain=0,interval=36):
    """Two compare sources, actual linked code, nonnested dispatch.

    Both sources retain their absolute release times; T1 reads its
    counter relative to compare equality, T0 samples its free-running
    phase. Artificial E service delay exposes retries and tracking lag.
    Neither nesting nor a complete competing-IRQ workload is claimed.
    """
    from collections import deque
    assert not gain or (advance and not negative and 0<gain<=16384)
    # A nonzero carry-in lead at the actual initial primary rate is
    # already physically delivered. The signed debt is therefore zero.
    initial_lead=(1000*gain)>>16
    c,move,errors,o=fixture(mod,el,img,negative,-initial_lead,initial_lead,
        False,rate=rate,ratio=ratio,e_steps=e_steps)
    assert img.sizes[OUTPUT]==17
    sign=-1 if negative else 1
    per_base=1+abs(mod.ecmp_sign(img.board,sign))*ratio
    c.put(move+pl.ADVANCE,gain,2)
    c.symput(OUTPUT,int(advance),1,15)
    c.symput(OUTPUT,interval,4,5)
    c.symput(OUTPUT,interval,4,9)
    c.symput(OUTPUT,1 if initial_lead else 0,1,13)
    c.mem[0x6e]=5
    queue_count=img.addr("PrintLine::queue")+pl.QUEUE_COUNT
    pin_level=int(not negative)
    c.mem[0x22]=(c.mem[0x22]&~64)|((pin_level if initial_lead else 1-pin_level)<<6)
    now=0;t1_due=0;e_due=None
    completed=delivered=base_requested=0;max_debt=0;retries=0;services=0;retirement_waits=0;overlap=0
    t1_calls=0;e_calls=0;max_lag=0
    own1=own0=0
    x_edges=[];e_edges=[];pending_since=deque();last_fall=None
    net_delivered=0;lead_variation=0;max_lead=initial_lead
    max_lead_jump=0;cancelled=0;alignments=0
    # In addition to the historical edge-referenced age, measure the
    # exact linked volatile int16 publication. Neither byte is alone
    # a visible new debt: both stores must execute with I=0.
    debt_addr=img.addr(OUTPUT)
    debt_bytes=set();debt_before=0;debt_publications=[]
    exact_pending_since=deque()
    exact_max_lag=0;exact_cancelled=0;exact_max_debt=0
    base_publication_offsets=[];base_publication_times=[];base_primary_times=[]
    maximum_retry_pending=0
    # Compare-anchor period lower bounds are distinct from physical
    # edge gaps. Index by completed logical slot (not vector number).
    base_slots=[];armed_next_periods=[]
    def publish(delta,timestamp):
        nonlocal cancelled,max_debt
        if not delta:return
        polarity=1 if delta>0 else -1
        for _ in range(abs(delta)):
            if pending_since and pending_since[-1][0]!=polarity:
                # A signed owner cancels opposite unserved demands.
                # Cancel newest first to retain the conservative oldest age;
                # no uniquely attributable physical pulse exists after cancellation.
                pending_since.pop()
                cancelled+=1
            else:
                pending_since.append((polarity,timestamp))
            max_debt=max(max_debt,len(pending_since))
    original_read=c.read
    original_write=c.write
    # The per-entry interpreter remains unchanged for isolated tests.
    # This fixture accounts Timer1 phase and the pending OCF0A witness.
    t1_elapsed=0;entry=0;visible_due=None
    def read(addr):
        if c.timer_live and addr==0x84:
            c.tcnt_latch=t1_elapsed+c.cy
            assert c.tcnt_latch<61001
            return c.tcnt_latch&255
        if c.timer_live and addr==0x85:return c.tcnt_latch>>8
        value=original_read(addr)
        if addr==0x35 and visible_due is not None and entry+c.cy>=visible_due:
            value|=2
        return value
    def write(addr,value):
        nonlocal visible_due,debt_before
        if addr==0x35 and value&2:visible_due=None
        if debt_addr<=addr<debt_addr+2:
            assert not c.flag(7),(img.board,"unmasked signed E store",hex(c.pc))
            assert addr not in debt_bytes,(img.board,"incomplete 16-bit E publication",hex(c.pc))
            if not debt_bytes:debt_before=c.get(debt_addr,2,signed=True)
            debt_bytes.add(addr)
        original_write(addr,value)
        if len(debt_bytes)==2:
            debt_publications.append((entry+c.cy,c.get(debt_addr,2,signed=True)-debt_before))
            debt_bytes.clear()
    c.read=read;c.write=write
    while c.get(queue_count) or c.mem[0x6e]&2:
        assert services<12000,(img.board,negative,advance,rate,ratio,late,completed,delivered)
        if services:now+=1 # mandatory top-level RETI resume; ideal NOP
        # T1 outranks Compare A. The extra E delay is an explicit test
        # input, not a proven interrupt response bound.
        e_available=e_due+late if e_due is not None else None
        now=max(now,min(t1_due,e_available if e_available is not None else t1_due))
        number=17 if t1_due<=now else 21
        entry=now
        before_pending=c.symget(OUTPUT,2,0,signed=True)
        before_lead=c.symget(OUTPUT,2,2,signed=True)
        before_direction=c.symget(OUTPUT,1,13,signed=True)
        before_remaining=c.get(move+pl.REMAINING,4,signed=True)
        before_count=c.get(queue_count)
        before_errors=[c.get(errors+4*a,4,signed=True) for a in range(4)]
        assert not debt_bytes
        debt_publications.clear()
        c.timeline=[];c.edges=[];c.calls=[];c.timer_writes=[]
        c.timer0_counter_samples=[];c.cy=5;c.sreg=0
        c.timer0_phase=(entry//64)&255;c.timer0_prescaler_phase=entry%64
        c.timer0_reads=0;c.timer0_flag_cleared_at_wrap=0
        c.timer_live=number==17
        visible_due=e_due
        if number==17:
            t1_elapsed=entry-t1_due
            old_top=c.get(0x88,2)
            assert t1_elapsed<=old_top,(img.board,"second T1 match outside model",t1_elapsed,old_top)
            c.mem[0x6f]=2;c.mem[0x36]=0
        else:
            assert e_due is not None and entry>=e_due+late
            assert c.mem[0x6e]&2
            c.mem[0x35]&=~2;visible_due=None
        prior_mask, prior_ocr = c.mem[0x6e], c.mem[0x47]
        c.run(number*4)
        assert c.sp==0x21ff and not c.return_stack and not debt_bytes
        now=entry+c.cy;services+=1
        after_pending=c.symget(OUTPUT,2,0,signed=True)
        after_lead=c.symget(OUTPUT,2,2,signed=True)
        assert 0<=after_lead<=16383
        if not gain:assert after_lead==0
        # Reconstruct each actual Timer0 compare publication. A T1 entry
        # with an already armed E clock must preserve the previous due.
        e_due = serial_e_deadline(c, number, entry, prior_mask, prior_ocr, e_due)
        if number==17:
            t1_calls+=1;own1+=c.cy
            # One CTC reset at the selected release; reject any trace
            # needing unmodelled additional reset during this vector.
            top=old_top;hi=top>>8
            for t,a,v in c.timer_writes:
                if a==0x89:
                    assert t+t1_elapsed<top+1
                    hi=v
                elif a==0x88:
                    assert t+t1_elapsed<top+1
                    top=(hi<<8)|v
                    assert t+t1_elapsed<=top
            assert top==c.get(0x88,2) and t1_elapsed+c.cy<top+1
            t1_due+=top+1
            assert not any(name.startswith("E") for name,state,t in c.edges)
            left=c.get(move+pl.REMAINING,4,signed=True)
            count=before_remaining-left
            assert count in (0,1)
            base_add=0
            if count:
                assert before_count
                next_base=((completed+1)*e_steps+99)//100
                new_base=next_base-base_requested
                assert new_base in (0,1)
                if new_base:assert advance or before_pending==0
                elif before_pending and not advance:overlap+=1
                base_requested=next_base
                xe=[entry+t for name,state,t in c.edges if name=="X" and state]
                assert len(xe)==1
                x_edges+=xe
                completed+=1
                if before_remaining>1:
                    period=c.symget("StepExecutor::stepIntervalTicks",4)
                    assert 0<period<=640000000,(img.board,period)
                    armed_next_periods.append(period)
                base_add=sign*new_base*per_base
                # Retain the historical edge-referenced metric for gain=0.
                # For nonzero gain use vector entry, which precedes both
                # actual publications and conservatively overstates their age.
                publish(base_add,entry if gain else xe[0])
            elif before_count and before_pending and not advance:
                maximum_retry_pending=max(maximum_retry_pending,abs(before_pending))
                retries+=int(before_remaining>0)
                retirement_waits+=int(before_remaining==0)
                assert not any(name in ("X","Y","Z") for name,state,t in c.edges)
                assert before_errors==[c.get(errors+4*a,4,signed=True) for a in range(4)]
                assert after_pending==before_pending
            if not c.get(queue_count):
                expected_lead=0
            elif count:
                # This serial vector publishes all nominal/ECMP steps first.
                product=gain*c.symget("StepExecutor::queuedRate",2)
                expected_lead=projected_lead(product,before_lead,before_pending+base_add)
            else:
                expected_lead=before_lead
            assert after_lead==expected_lead,(img.board,gain,completed,before_lead,after_lead,expected_lead)
            lead_add=after_lead-before_lead
            publish(lead_add,entry)
            lead_variation+=abs(lead_add)
            max_lead=max(max_lead,after_lead)
            max_lead_jump=max(max_lead_jump,abs(lead_add))
            assert after_pending-before_pending==base_add+lead_add
            expected=[sign]*abs(base_add)+([lead_add] if lead_add else [])
            actual=[v for _,v in debt_publications if v]
            assert actual==expected,(img.board,"actual publication order",actual,expected)
            # Ignore a zero-delta store, but never invent a publication
            # from an edge or from a change in the reference ledger.
            actual_publications=[(t,v) for t,v in debt_publications if v]
            if base_add:
                assert count and len(xe)==1
                first=actual_publications[0][0]
                last=actual_publications[abs(base_add)-1][0]
                base_publication_offsets.extend((first-xe[0],last-xe[0]))
                base_publication_times.append((first,last))
                base_primary_times.append(xe[0]);base_slots.append(completed)
            for t,delta in actual_publications:
                polarity=1 if delta>0 else -1
                for _ in range(abs(delta)):
                    if exact_pending_since and exact_pending_since[-1][0]!=polarity:
                        exact_pending_since.pop();exact_cancelled+=1
                    else:
                        exact_pending_since.append((polarity,t))
                    exact_max_debt=max(exact_max_debt,len(exact_pending_since))
            if before_count and not c.get(queue_count) and not advance:
                assert after_pending==0 and not pending_since
        else:
            e_calls+=1;own0+=c.cy
            assert before_lead==after_lead
            alignments+=int(before_direction!=c.symget(OUTPUT,1,13,signed=True))
            ep=[(state,entry+t) for name,state,t in c.edges if name=="E0"]
            assert not any(name in ("X","Y","Z","E1") for name,state,t in c.edges)
            assert [state for state,t in ep]==([1,0] if before_pending!=after_pending else [])
            if ep:
                pulse_sign=1 if before_pending>0 else -1
                assert after_pending==before_pending-pulse_sign
                assert pending_since and (c.mem[0x22]>>6)&1==int(pulse_sign>0)
                assert before_direction==pulse_sign
                rise,fall=ep[0][1],ep[1][1]
                if e_edges:assert rise-e_edges[-1]>=interval*64
                if last_fall is not None:assert rise-last_fall>=31
                assert fall-rise>=31
                request_sign,stamp=pending_since.popleft()
                assert request_sign==pulse_sign
                max_lag=max(max_lag,rise-stamp)
                assert [v for _,v in debt_publications if v]==[-pulse_sign]
                exact_sign,exact_stamp=exact_pending_since.popleft()
                assert exact_sign==pulse_sign and rise>=exact_stamp
                exact_max_lag=max(exact_max_lag,rise-exact_stamp)
                e_edges.append(rise);last_fall=fall;delivered+=1
                net_delivered+=pulse_sign
            else:
                assert not any(v for _,v in debt_publications)
        assert after_pending==sign*base_requested*per_base+after_lead-initial_lead-net_delivered
        assert len(pending_since)==len(exact_pending_since)==abs(after_pending)
        assert exact_cancelled==cancelled
        if pending_since:
            assert pending_since[0][0]==exact_pending_since[0][0]==(1 if after_pending>0 else -1)
        if not advance:assert len(pending_since)<=2
        max_debt=max(max_debt,len(pending_since))
    assert completed==100 and base_requested==e_steps
    assert after_lead==0 and e_due is None and not c.get(queue_count)
    held=bool(pending_since)
    if held:
        # The existing Advance mismatch singleton is intentionally not
        # armed until another request or a drain. Do not silently call it
        # delivered, or claim a finite tracking-lag bound for it.
        assert gain and advance and abs(after_pending)==1
        assert c.symget(OUTPUT,1,13,signed=True)!=(1 if after_pending>0 else -1)
    if not gain:assert delivered==e_steps*per_base and not held
    if e_edges:assert now-e_edges[-1]>=interval*64
    gaps=[b-a for a,b in zip(x_edges,x_edges[1:])]
    assert len(base_publication_times)==len(base_primary_times)==e_steps
    assert exact_max_debt>=max_debt
    base_gaps=[b[0]-a[1] for a,b in zip(base_publication_times,base_publication_times[1:])]
    edge_gaps=[b-a for a,b in zip(base_primary_times,base_primary_times[1:])]
    jitter=max([0]+[edge-gap for edge,gap in zip(edge_gaps,base_gaps)])
    assert len(armed_next_periods)==99 and len(base_slots)==e_steps
    nominal_gaps=[sum(armed_next_periods[a-1:b-1])
                  for a,b in zip(base_slots,base_slots[1:])]
    anchor_slacks=[actual-nominal for actual,nominal in zip(base_gaps,nominal_gaps)]
    # Ordinary queued single-slot timing: base E publication precedes
    # the previous primary anchor, and the next publication follows
    # the next nominal compare. The current isolated fixture verifies
    # the resulting lower bound without subtracting edge jitter.
    assert all(v>=0 for v in anchor_slacks),(img.board,rate,ratio,late,anchor_slacks)
    return dict(negative=negative,advance=advance,nominalPrimaryRate=rate,
        ecmpRatio=ratio,lateCycles=late,nominalESteps=e_steps,completedSlots=completed,physicalEPulses=delivered,
        overlapXYZSlots=overlap,
        maxPending=max_debt,maxPublicationToPhysicalCycles=max_lag,
        nominalDebtRetries=retries,retirementWaits=retirement_waits,
        minimumXGapCycles=min(gaps),maximumXGapCycles=max(gaps),
        timer1Invocations=t1_calls,timer0Invocations=e_calls,own1=own1,own0=own0,
        elapsedCycles=now,gainQ16=gain,calibratedIntervalTicks=interval,
        initialDeliveredLead=initial_lead,maximumLead=max_lead,
        absoluteLeadVariation=lead_variation,maximumLeadPublication=max_lead_jump,
        cancelledOppositePairs=cancelled,netPhysicalE=net_delivered,
        directionAlignments=alignments,heldMismatchSingleton=held,
        oldestUndeliveredAgeAtEnd=(now-pending_since[0][1] if held else 0),
        lagReference=("vectorEntryUpper" if gain else "primaryRisingEdge"),
        exactAtomicPublication=dict(maximumLagCycles=exact_max_lag,
            maximumPendingDuringPublications=exact_max_debt,
            oldestUndeliveredAgeAtEnd=(now-exact_pending_since[0][1] if held else 0),
            minBasePublicationOffsetFromPrimaryEdge=min(base_publication_offsets),
            maxBasePublicationOffsetFromPrimaryEdge=max(base_publication_offsets),
            minLastToFirstBasePublicationGap=min(base_gaps) if base_gaps else None,
            maximumObservedBaseGapReductionCycles=jitter,
            minimumArmedPeriodSumBetweenBasePublications=min(nominal_gaps) if nominal_gaps else None,
            minimumObservedCompareAnchorSlackCycles=min(anchor_slacks) if anchor_slacks else None,
            compareAnchorGapChecks=len(anchor_slacks),
            compareAnchorScope="single queued X-primary segment, ordinary sole-slot timing, no nested IRQs",
            maximumPendingAtRetry=maximum_retry_pending,
            conditionalNoNesting=True,notAProductionJitterBound=True),
        releaseProof=False)

def load_energy():
    spec=importlib.util.spec_from_file_location("energy",Path(__file__).with_name("current-direct-energy-linked.py"))
    el=importlib.util.module_from_spec(spec);spec.loader.exec_module(el)
    el.FAST_PROFILE=el.COMPACT=el.QUEUE_ENERGY=True
    # This gate tests the common physical owner, not the historical mode.
    # Require its exact linked member offsets, never accept Layout10.
    el.sl.LAYOUT["ExtrusionOutput"]=(17,{"pendingSteps_":0,"leadSteps_":2,
        "relaxTicks_":4,"stepInterval_":5,"cooldownRemaining_":9,
        "direction_":13,"draining_":14,"advanceEnabled_":15,"inhibitMask_":16})
    return el

def replay_board(task):
    evidence,archive,board,metadata,board_irq,rx_transport=task
    started=time.perf_counter()
    # Each process owns its mutable interpreter, setup hooks and layout tables.
    # Only the already validated input archive and source evidence are shared.
    el=load_energy()
    mod=el.load_interpreter(evidence)
    from foreground_fixture import required_layout
    from dms_foreground import required_layout as dms_layout
    from command_foreground import required_layout as command_layout
    from planner_foreground import required_layout as planner_layout
    el.original_layout(evidence/board/'build/Repetier.ino.elf',
        {**required_layout(board),**dms_layout(),**command_layout(),**planner_layout()})
    img=mod.Image(archive,board)
    assert board_irq["17"]["conditionalOwnCpuBudget"]["elfSha256"]==metadata["elf_sha256"]
    assert rx_transport['elf_sha256']==metadata['elf_sha256']
    from queued_e_wait import replay_queued_e_wait
    queued_e_wait = replay_queued_e_wait(mod, img, board_irq, rx_transport)
    # Decide this small phase-sensitive startup proof before the expensive
    # chain/peripheral matrix. A changed binary can alter the arm phase.
    reset_start_cases = replay_reset_start(mod, img) if board == 'RF2000v2' else None
    # Fail early on the new live storage case, without removing existing gates.
    from mesh_live_linked import replay_mesh_live, replay_mesh_overcredit
    mesh_overcredit=replay_mesh_overcredit(mod,img,board_irq,rx_transport)
    mesh_live=replay_mesh_live(mod,img,board_irq,rx_transport)
    from mesh_live_linked import replay_mesh_case, measured_profile_case
    mesh_measured=[]
    for direction in ('down','up'):
        profile=measured_profile_case(direction)
        early=replay_mesh_case(mod,img,board_irq,rx_transport,127,'early',profile)
        mesh_measured.extend(early)
        if any(row['actualPeripherals']['actualTwi']['controlReadTies'] for row in early):
            mesh_measured.extend(replay_mesh_case(mod,img,board_irq,rx_transport,127,'late',profile))
    from mesh_active_cmp import replay_active_cmp
    mesh_active=[]
    for direction in ('down','partial-up'):
        early=replay_active_cmp(mod,img,board_irq,rx_transport,direction,'early')
        mesh_active.extend(early)
        if any(row['actualPeripherals']['actualTwi']['controlReadTies'] for row in early):
            mesh_active.extend(replay_active_cmp(mod,img,board_irq,rx_transport,direction,'late'))
    from mesh_cmp_pair import replay_cmp_pair
    mesh_pair=replay_cmp_pair(mod,img,board_irq,rx_transport,'early')
    if any(row['actualPeripherals']['actualTwi']['controlReadTies'] for row in mesh_pair):
        mesh_pair.extend(replay_cmp_pair(mod,img,board_irq,rx_transport,'late'))
    from mesh_powered import replay_powered
    mesh_powered=replay_powered(mod,img,board_irq,rx_transport,'early')
    if any(row['actualPeripherals']['actualTwi']['controlReadTies'] for row in mesh_powered):
        mesh_powered.extend(replay_powered(mod,img,board_irq,rx_transport,'late'))
    if board=='RF2000-X44':
        # The same single-tool ELF, with only the operator setting changed.
        for accessory in ('X19 On','X44 Auto'):
            early=replay_powered(mod,img,board_irq,rx_transport,accessory=accessory)
            mesh_powered.extend(early)
            if any(row['actualPeripherals']['actualTwi']['controlReadTies'] for row in early):
                mesh_powered.extend(replay_powered(mod,img,board_irq,rx_transport,'late',accessory=accessory))
    from mesh_fault_linked import replay_fault_case
    mesh_fault=[];mesh_powered_fault=[]
    for powered,rows in ((False,mesh_fault),(True,mesh_powered_fault)):
        for mode in ('M112','sticky-FE'):
            early=replay_fault_case(mod,img,board_irq,rx_transport,mode,'early',powered=powered)
            rows.extend(early)
            if any(row['controlReadTies'] for row in early):
                rows.extend(replay_fault_case(mod,img,board_irq,rx_transport,mode,'late',powered=powered))
    from mesh_short_reserve import replay_short_reserve_matrix
    mesh_short=replay_short_reserve_matrix(mod,img,board_irq,rx_transport)
    rows=[trial(mod,el,img,*args) for args in itertools.product(
        (False,True),(0,2500,16383),(False,True),(False,True),(False,True))]
    physical=[physical_trial(mod,el,img,*args) for args in itertools.product(
        (False,True),(False,True),(1,36,254,255,100000),(0,17000),
        range(2 if board in ('RF2000','RF2000v2') else 1))]
    joint=[joint_serial_trial(mod,el,img,negative,*case)
        for negative in (False,True)
        for case in ((False,1000,1,0),(False,5000,0,0),
                     (False,10000,1,0),(False,5000,1,17000),
                     (True,10000,1,0),(True,10000,1,17000),
                     (False,5000,1,0,23),(False,5000,1,17000,23))]
    # Factory 32-microstep E calibration at 25mm/s: v2 256
    # steps/mm -> 40 ticks; the other boards 280 -> 36 ticks.
    interval=40 if board=="RF2000v2" else 36
    lead_joint=[joint_serial_trial(mod,el,img,False,True,rate,ratio,late,steps,gain,interval)
        for rate,ratio,late,steps,gain in (
            (1000,0,0,100,1310),
            (5000,0,0,100,1310),
            (5000,1,0,100,1310),
            (5000,1,0,23,301),
            (5000,1,17000,23,301),
            (5000,1,0,100,16384))]
    stable_rows=replay_nested(mod,img,board_irq,stable_cmp=True)
    hardware_order_failure = evidence/'task0032'/f'hardware-order-failure-{board}.json'
    hardware_order_failure.unlink(missing_ok=True)
    result=dict(queuedEWaitRxCases=queued_e_wait,
                meshLiveServiceCases=mesh_live,meshOvercreditCases=mesh_overcredit,
        meshMeasuredProfileCases=mesh_measured,meshActiveCmpCases=mesh_active,meshContinuousPairCases=mesh_pair,
        meshPoweredCases=mesh_powered,
        meshFaultAdmissionCases=mesh_fault,meshPoweredFaultCases=mesh_powered_fault,
        meshShortReserveCases=mesh_short,
        debtBoundaryCases=rows,physicalCases=physical,
        jointSerialCases=joint,nonzeroLeadJointSerialCases=lead_joint,
        continuousChainCases=replay_chains(mod,img,board_irq),
        nestedChainCases=replay_nested(mod,img,board_irq),
        stableCmpChainCases=stable_rows,
        initialTimer0PhaseCases=replay_initial_timer_phase(mod,img,board_irq,stable_rows),
        nestedRxCases=replay_nested_rx(mod,img,board_irq,rx_transport),
        jointPeripheralCases=replay_joint_peripherals(mod,img,board_irq,rx_transport),
        jointForegroundCases=replay_joint_foreground(mod,img,board_irq,rx_transport,
                                                      failure_path=hardware_order_failure),
        jointDmsCases=replay_joint_dms(mod,img,board_irq,rx_transport),
        jointTxCases=replay_joint_tx(mod,img,board_irq,rx_transport),
        jointCommandCases=replay_joint_commands(mod,img,board_irq,rx_transport),
        jointPlannerCases=replay_joint_planner(mod,img,board_irq,rx_transport),
        jointPlannerExtrusionCases=replay_joint_planner_extrusion(mod,img,board_irq,rx_transport),
        jointSustainedRxCases=replay_joint_sustained_rx(mod,img,board_irq,rx_transport),
        rxControlCases=replay_rx_controls(mod,img,rx_transport),
        ecmpFloatHelperCases=replay_ecmp_math(mod,img),
        ecmpRoundingProof=review_ecmp_rounding(img,(evidence/board/'disassembly.txt').read_text()))
    from g1_cost_partition import partition_board
    result['g1CostPartition'] = partition_board(result, detailed=True)
    if reset_start_cases is not None:
        result['resetStartCases'] = reset_start_cases
    print(board,len(rows),"linked debt boundary/retry cases",
        "elapsed_seconds=%.3f"%(time.perf_counter()-started),flush=True)
    return board,result

def run_board_jobs(worker,tasks,jobs):
    if jobs<1:
        raise ValueError("jobs must be positive")
    if jobs==1:
        return [worker(task) for task in tasks]
    # Spawn cannot inherit an already patched interpreter from another board.
    # map preserves input order; an exception prevents publishing any result.
    with ProcessPoolExecutor(max_workers=jobs,
            mp_context=multiprocessing.get_context("spawn")) as pool:
        return list(pool.map(worker,tasks))

def positive_jobs(value):
    try:
        jobs=int(value)
    except ValueError:
        raise argparse.ArgumentTypeError("jobs must be a positive integer")
    if jobs<1:
        raise argparse.ArgumentTypeError("jobs must be a positive integer")
    return jobs

def available_cpus():
    try:
        return max(1,len(os.sched_getaffinity(0)))
    except (AttributeError,OSError):
        return os.cpu_count() or 1

def write_report(out,result):
    temporary=None
    try:
        with tempfile.NamedTemporaryFile(mode="w",encoding="utf-8",
                dir=out.parent,prefix=out.name+".",suffix=".tmp",delete=False) as f:
            temporary=Path(f.name)
            json.dump(result,f,indent=2)
            f.write("\n")
        temporary.replace(out)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--evidence",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--jobs",type=positive_jobs,default=1,
        help="parallel board processes, capped by available CPUs and board count (default: 1)")
    a=p.parse_args()
    started=time.perf_counter()
    # An unsuccessful rerun must not leave an older report at the requested path.
    a.out.unlink(missing_ok=True)
    el=load_energy()
    boards=el.sl.lt.BOARDS
    jobs=min(a.jobs,available_cpus(),len(boards))
    print("Linked debt replay: boards=%d jobs=%d"%(len(boards),jobs),flush=True)
    result={"scope":__doc__,"boards":{},"releaseProof":False,
        "timer0CompareFlagDelayCycles":64,
        "foregroundModel":"Reference cases retain the ideal NOP stream; jointForegroundCases execute persistent real main under their declared warm contract"}
    with tempfile.TemporaryDirectory() as d:
        archive=Path(d)/"firmware.zip"
        result["candidate_sha"],result["metadata"]=el.sl.evidence(a.evidence,archive)
        irq=json.loads((a.evidence/"task0032/irq-cpu.json").read_text())
        assert irq["testedMerge"]==result["candidate_sha"]
        transport=json.loads((a.evidence/"task0032/linked-transport.json").read_text())
        assert transport['candidate_sha']==result['candidate_sha']
        tasks=[(a.evidence,archive,board,result["metadata"][board],
                irq["boards"][board],transport["boards"][board]) for board in boards]
        from mesh_live_diagnostic import bundle
        bundle(a.evidence,result['candidate_sha'])
        completed=run_board_jobs(replay_board,tasks,jobs)
        assert [board for board,_ in completed]==list(boards)
        result["boards"].update(completed)
    write_report(a.out,result)
    print("Linked debt replay complete: elapsed_seconds=%.3f"%
        (time.perf_counter()-started),flush=True)

if __name__=="__main__":main()
