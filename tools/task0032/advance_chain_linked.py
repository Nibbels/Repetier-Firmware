#!/usr/bin/env python3
"""Continuous reserved queue joins with real T1 and T0A, serial IRQ model.

No nested service, foreground publication, or release claim. All queue
slots are prepared before starting. Never inject physical E deliveries.
"""
import printline_layout as pl
from bisect import bisect_left, bisect_right
from collections import deque
from functools import partial
from advance_arrival import (window_service_budget, NominalChainEnvelope, projected_lead,
                             PreparedQueueEnvelope, queue_work_class)
from advance_service import ENTRY
from timer0_compare import serial_e_deadline

OUTPUT="Printer::extrusionOutput"
PREPARED_ACCELERATION=228570

class MotionPathCharge:
    """Match visited instruction addresses to the same-image CFG cost classes."""
    def __init__(self, irq):
        proof=irq["17"]["conditionalOwnCpuBudget"]
        assert proof["closedConditionalGraph"] and not proof["includesNestedIrqTime"]
        paths=proof["pathBudget"]
        assert paths["closedConditionalPaths"]
        self.landmarks={}
        for name,addresses in paths["landmarks"].items():
            for address in addresses:
                self.landmarks.setdefault(int(address,16),set()).add(name)
        rows=paths["byAssumedMaxGroup"]["1"]["classes"]
        self.costs={tuple(sorted(row["visitedLinkedWork"])):
                    (row["bodyUpperCycles"]+ENTRY,row["admissionBlockedBodyUpperCycles"]+ENTRY)
                    for row in rows}
        assert all(0<blocked<=own for own,blocked in self.costs.values())
        assert len(self.costs)==len(rows)
        assert not irq["21"]["unresolvedOwnCpuCycles"] and not irq["21"]["interruptOpenSites"]
        self.e_own=irq["21"]["ownCpuBodyCycles"]+ENTRY
        entry=irq["17"]["pendingAdvanceGate"].get("gateEntry")
        self.entry_gate=int(entry,16) if entry else None
        gate=irq["17"]["pendingAdvanceGate"].get("cmpServiceAdmissionGate")
        self.cmp_gate=int(gate,16) if gate else None
        pre_gate=irq["17"]["pendingAdvanceGate"].get("cmpPreServiceAdmissionGate")
        self.cmp_pre_gate=int(pre_gate,16) if pre_gate else None

    def classify(self, timeline, observed):
        tags=set()
        for _,pc,*_ in timeline:
            if pc in self.landmarks:tags.update(self.landmarks[pc])
        key=tuple(sorted(tags))
        assert key in self.costs,(key,"no matching CFG class")
        cost,blocked=self.costs[key]
        assert observed<=cost,(key,observed,cost)
        return key,cost,blocked

def primary_edge_timing(periods,rises,maximum):
    """Observed physical X cadence, independent of final E settlement.

    A destination slot's armed period is a lower edge gap in this ready
    single-primary scope: the previous compare anchor is sampled after
    the previous X rise, and the next compare never repays that prefix.
    Any IRQ latency, extra compare subevents or E wait can only delay
    the next rise. The first interval has no previous physical edge;
    do not mix initial activation or final E cooldown into the rate.
    No measured timing statistic is a workload arrival certificate.
    """
    assert len(periods)==len(rises) and periods
    assert maximum>0 and all(p>0 for p in periods)
    gaps=[b-a for a,b in zip(rises,rises[1:])]
    pairs=list(zip(periods[1:],gaps))
    assert all(actual>=planned for planned,actual in pairs)
    def stats(rows):
        if not rows:return None
        requested=sum(p for p,a in rows);actual=sum(a for p,a in rows)
        return dict(gaps=len(rows),requestedCycles=requested,actualCycles=actual,
                    minimumGapCycles=min(a for p,a in rows),
                    maximumGapExcessCycles=max(a-p for p,a in rows),
                    minimumGapExcessCycles=min(a-p for p,a in rows),
                    meanPhysicalStepsPerSecond=16000000*len(rows)/actual,
                    meanRateShortfallPercent=100*(actual-requested)/actual)
    plateau=(16000000+maximum-1)//maximum
    return dict(allEdgeGaps=stats(pairs),
                nominalMaximumPeriodEdgeGaps=stats([(p,a) for p,a in pairs if p==plateau]),
                nominalMaximumPeriodCycles=plateau,releaseProof=False)


def signed_epoch_trace(publications, alignments):
    """Check the serial linked owner's same-sign |pending|>=2 epochs.

    Direction changes cannot recur within such an epoch; sign changes
    or a return to singleton/zero end it. Includes intermediate debt
    after each committed 16-bit publication, not only ISR exit values.
    """
    pending=lead=epoch_sign=epoch_alignments=epoch_count=max_alignments=0
    peak_lead=0;peak_pending=0;min_q=max_q=0
    events=sorted(publications+[(t,sign,"alignment") for t,sign in alignments])
    assert len({t for t,_,_ in events})==len(events)
    for _,value,kind in events:
        if kind=="alignment":
            assert value in (-1,1) and value*pending>0
            if epoch_sign:
                assert value==epoch_sign
                epoch_alignments+=1
                assert epoch_alignments<=1
                max_alignments=max(max_alignments,epoch_alignments)
            continue
        pending+=value
        if kind=="lead":
            lead+=value
            assert 0<=lead<=16383
        peak_lead=max(peak_lead,lead)
        peak_pending=max(peak_pending,abs(pending))
        min_q=min(min_q,pending-lead);max_q=max(max_q,pending-lead)
        sign=(1 if pending>0 else -1) if abs(pending)>=2 else 0
        if sign!=epoch_sign:
            epoch_count+=int(bool(sign))
            epoch_sign=sign
            epoch_alignments=0
    return dict(highDebtEpochs=epoch_count,maximumAlignmentsPerHighDebtEpoch=max_alignments,
                totalDirectionChanges=len(alignments),maximumObservedLead=peak_lead,
                maximumAtomicPending=peak_pending,minimumAtomicBaseResidual=min_q,
                maximumAtomicBaseResidual=max_q,releaseProof=False)

def observed_windows(publications, services, motion, rises, changes, elapsed, interval,
                     ratio_publications, motion_classes, e_own, base_times,
                     ratio_upper, lead_upper, response_waits, alignments, nominal_envelope,
                     independent_envelope, motion_own=None, other_reasons=None):
    """Exact maxima for finite serial traces, not workload arrival bounds.

    All event counts use half-open integer-cycle windows. A vector
    intersecting the left boundary is charged in full as carry-in.
    Enumerate every breakpoint of every count/carry function. The
    conditional service contract overcharges every intersecting T1
    vector as a possible control mutation; no assumed future arrivals.
    """
    stamps=[t for t,_,_ in publications]
    assert stamps==sorted(stamps)
    signed=[0];magnitude=[0];mutations=[0];base=[0];lead=[0]
    net_base=[0];net_lead=[0]
    firsts=[first for _,first,last in base_times]
    assert firsts==sorted(firsts) and all(first<=last for _,first,last in base_times)
    assert all(prev[2]<cur[1] for prev,cur in zip(base_times,base_times[1:]))
    assert 0<=ratio_upper<=1<<23 and 0<=lead_upper<=16383
    for _,v,kind in publications:
        signed.append(signed[-1]+v)
        magnitude.append(magnitude[-1]+(abs(v) if kind!="service" else 0))
        mutations.append(mutations[-1]+int(kind!="service"))
        base.append(base[-1]+(abs(v) if kind=="base" else 0))
        lead.append(lead[-1]+(abs(v) if kind=="lead" else 0))
        net_base.append(net_base[-1]+(v if kind=="base" else 0))
        net_lead.append(net_lead[-1]+(v if kind=="lead" else 0))
    def vector_arrays(v):
        starts=[a for a,b in v];ends=[b for a,b in v]
        assert all(a<b for a,b in v)
        assert all(b<=c for (_,b),(c,_) in zip(v,v[1:]))
        own=[0]
        for a,b in v:own.append(own[-1]+b-a)
        return starts,ends,own
    es,ee,ec=vector_arrays(services);ts,te,tc=vector_arrays(motion)
    if motion_own is not None:
        assert len(motion_own)==len(motion)
        tc=[0]
        for (start,end),own in zip(motion,motion_own):
            assert 0<own<=end-start
            tc.append(tc[-1]+own)
    ws,we,wc=vector_arrays(response_waits)
    service_ends=dict(services)
    ds,de,_=vector_arrays([(t,service_ends[t]) for t,_ in alignments])
    def clipped_wait(start,end):
        lo,hi=bisect_right(we,start),bisect_left(ws,end)
        if lo==hi:return 0
        total=wc[hi]-wc[lo]-max(0,start-ws[lo])-max(0,we[hi-1]-end)
        assert 0<=total<=end-start
        return total
    assert len(motion_classes)==len(motion) and e_own>0
    assert other_reasons is not None and len(other_reasons)==len(motion)
    cfg=[0];blocked_cfg=[0];class_vectors={}
    work_counts={k:[0] for k in ('transition','planOnly','other','planOnlyRecompute','scaleDivide','restPeriod','longChunk','idleTail','eWait','cmpShort')}
    terminal_idle_seen=False
    for (start,end),(key,cost,blocked),reason in zip(motion,motion_classes,other_reasons):
        cfg.append(cfg[-1]+cost)
        blocked_cfg.append(blocked_cfg[-1]+blocked)
        category=queue_work_class(key)
        # No plan, activation, retirement or queue retry after terminal
        # idle. A long/CMP subevent may occur on either side of the cut.
        terminal_idle_seen |= reason=='idleTail'
        if terminal_idle_seen:assert category=='other' and reason in ('idleTail','longChunk','cmpShort')
        flags={category}
        assert not set(key)&{'directExecutor','directEnergyPlan','queueNominalY'}
        if category=='other':
            assert reason in ('longChunk','idleTail','eWait','cmpShort')
            flags.add(reason)
        else:assert reason is None
        if category=='planOnly' and 'queueRecompute' in key:flags.add('planOnlyRecompute')
        if 'queueScaleDivide' in key:flags.add('scaleDivide')
        if 'queueRestPeriod' in key:flags.add('restPeriod')
        for k,counts in work_counts.items():counts.append(counts[-1]+int(k in flags))
        label=','.join(key) if key else 'none'
        starts,ends=class_vectors.setdefault(label,([],[]))
        starts.append(start);ends.append(end)
    assert list(ratio_publications)==sorted(ratio_publications)
    boundaries=set(stamps+es+ee+ts+te+rises+changes+list(ratio_publications)+ws+we)
    rows=[]
    for w in (640,1280,4096,16384,160000):
        starts={0,elapsed}
        for t in boundaries:
            # Count breakpoints plus the clipped response-overlap slope
            # changes when either window endpoint crosses an interval.
            starts.update((t,t+1,t-w,t-w+1))
        maxima=dict(carryPending=0,absoluteAdditions=0,atomicAdditions=0,
                    baseAdditions=0,leadVariation=0,absoluteNetBase=0,
                    absoluteNetLead=0,nominalFirstStores=0,timer1Intersecting=0,
                    comparePendingWaitCycles=0,directionServicesIntersecting=0,
                    timer0Intersecting=0,physicalRises=0,scaleChanges=0,
                    ratioPublications=0,conditionalServices=0,timer1OwnCycles=0,timer0OwnCycles=0,
                    jointMotionOwnCycles=0,cfgMotionUpperCycles=0,jointCfgChargeUpperCycles=0,
                    cfgMotionAdmissionBlockedUpperCycles=0)
        class_max={name:0 for name in class_vectors}
        work_max={k:0 for k in work_counts}
        observed_phase=set()
        slack=None
        tested=0
        for start in sorted(t for t in starts if 0<=t<=elapsed):
            end=start+w
            i=bisect_left(stamps,start);j=bisect_left(stamps,end)
            carry=abs(signed[i])
            mag=magnitude[j]-magnitude[i];mut=mutations[j]-mutations[i]
            nbase=bisect_left(firsts,end)-bisect_left(firsts,start)
            signed_base=net_base[j]-net_base[i];signed_lead=net_lead[j]-net_lead[i]
            # Independent signed conservation check including at most
            # one split extra store per boundary. Opposite signs may
            # inflate absolute additions but not this net sum.
            assert abs(signed_base)<=nbase+(nbase*ratio_upper+(1<<23)-1)//(1<<23)+2*int(ratio_upper>0)
            assert abs(signed_lead)<=lead_upper
            tlo,thi=bisect_right(te,start),bisect_left(ts,end)
            elo,ehi=bisect_right(ee,start),bisect_left(es,end)
            n1=thi-tlo;n0=ehi-elo
            c1=tc[thi]-tc[tlo];c0=ec[ehi]-ec[elo]
            cfg_cycles=cfg[thi]-cfg[tlo]
            for name,(class_starts,class_ends) in class_vectors.items():
                n=bisect_left(class_starts,end)-bisect_right(class_ends,start)
                class_max[name]=max(class_max[name],n)
            for k,counts in work_counts.items():
                work_max[k]=max(work_max[k],counts[thi]-counts[tlo])
            observed_phase.add(tuple(work_counts[k][thi]-work_counts[k][tlo]
                                     for k in ('planOnly','planOnlyRecompute','idleTail')))
            sc=bisect_left(changes,end)-bisect_left(changes,start)
            rp=bisect_left(ratio_publications,end)-bisect_left(ratio_publications,start)
            # Ratio publication changes future base additions, not the E clock.
            # Its own foreground work remains an external timing obligation.
            bound=window_service_budget(w,carry,mag,mut+n1+sc,interval)["upperServices"]
            assert n0<=bound,(w,start,n0,bound,carry,mag,mut,n1)
            tested+=1
            slack=bound-n0 if slack is None else min(slack,bound-n0)
            values=dict(carryPending=carry,absoluteAdditions=mag,atomicAdditions=mut,
                baseAdditions=base[j]-base[i],leadVariation=lead[j]-lead[i],
                absoluteNetBase=abs(signed_base),absoluteNetLead=abs(signed_lead),
                nominalFirstStores=nbase,
                comparePendingWaitCycles=clipped_wait(start,end),
                directionServicesIntersecting=bisect_left(ds,end)-bisect_right(de,start),
                timer1Intersecting=n1,timer0Intersecting=n0,
                physicalRises=bisect_left(rises,end)-bisect_left(rises,start),
                scaleChanges=sc,ratioPublications=rp,conditionalServices=bound,timer1OwnCycles=c1,
                timer0OwnCycles=c0,jointMotionOwnCycles=c1+c0,
                cfgMotionUpperCycles=cfg_cycles,jointCfgChargeUpperCycles=cfg_cycles+n0*e_own,
                cfgMotionAdmissionBlockedUpperCycles=blocked_cfg[thi]-blocked_cfg[tlo])
            for k,v in values.items():maxima[k]=max(maxima[k],v)
        envelope=nominal_envelope.base_upper(w,ratio_upper)
        assert maxima["nominalFirstStores"]<=envelope["nominalFirstStoresUpper"]
        assert maxima["baseAdditions"]<=envelope["absoluteBaseAdditionsUpper"]
        assert maxima["absoluteNetBase"]<=envelope["absoluteNetBaseUpper"]
        independent=independent_envelope.upper(w,ratio_upper)
        for observed,upper in (("nominalFirstStores","nominalFirstStoresUpper"),
                ("baseAdditions","absoluteBaseAdditionsUpper"),("absoluteNetBase","absoluteNetBaseUpper"),
                ("leadVariation","leadVariationUpperSteps"),("absoluteNetLead","absoluteNetLeadUpperSteps"),
                ("absoluteAdditions","absoluteAdditionsUpper"),("atomicAdditions","atomicAdditionsUpper")):
            assert maxima[observed]<=independent[upper],(w,observed,maxima[observed],independent[upper])
        fixed=independent['fixedProfileWindowCounts']
        if fixed is not None:
            cover=fixed['planRampIdleCover']
            assert all(any(a>=p and b>=r and c>=i for a,b,c in cover)
                       for p,r,i in observed_phase),(w,'fixed phase joint count')
        assert work_max["transition"]<=independent["queueTransitionIntersectingUpper"]
        assert work_max["planOnly"]<=independent["queuePlanOnlyIntersectingUpper"]
        for name,upper in (("planOnlyRecompute","queuePlanOnlyRecomputeUpper"),
                           ("scaleDivide","queueScaleDivideUpper"),("restPeriod","queueRestPeriodUpper")):
            assert independent[upper] is not None and work_max[name]<=independent[upper],(name,work_max[name],independent[upper])
        other=independent['zeroCorrectionXChainOther'] or independent['stableCmpXChainOther']
        assert other is not None
        assert work_max['other']<=other['total']
        assert work_max['cmpShort']<=other['counts'].get('cmpShort',0)
        for name,upper in other['counts'].items():
            assert work_max[name]<=upper,(w,name,work_max[name],upper)
        direction=independent['fixedProfileDirectionEnvelope']
        fixed_service=None
        if direction is not None:
            assert maxima['directionServicesIntersecting']<=direction['directionServicesUpper']
            assert maxima['carryPending']<=direction['carryPendingUpper']
            # No reset, drain, policy or calibration change in this
            # fixed-profile Advance scope. Only atomic base/lead stores
            # can arm an idle compare. Charge one extra boundary start.
            mutation_upper=independent['atomicAdditionsUpper']
            fixed_service=window_service_budget(w,direction['carryPendingUpper'],
                independent['absoluteAdditionsUpper'],mutation_upper,interval,
                cold_starts=mutation_upper+1,direction_services=direction['directionServicesUpper'],
                guard_arms=mutation_upper+1)
            assert maxima['timer0Intersecting']<=fixed_service['upperServices']
        rows.append(dict(windowCycles=w,checkedStarts=tested,observedMaxima=maxima,
                         independentFixedProfileECompareUpper=fixed_service,
                         independentPreparedChainEnvelope=independent,
                         observedQueueWorkClassMaxima=work_max,
                         conditionalPreparedChainEnvelope=envelope,
                         observedClassCountMaxima=class_max,
                         minimumConditionalServiceSlack=slack,releaseProof=False))
    return rows

def assert_zero_correction(c):
    # The current linked adapter independently validates these DWARF offsets.
    # No target owner is injected in these X-only prepared chain fixtures.
    assert c.symget("Printer::zMotion",4,12,signed=True)==0
    assert c.symget("Printer::zMotion",4,16,signed=True)==0


def other_queue_reason(c,key,wait,old_count,old_top,final_top,cmp_target=0):
    assert 'queueNominalZ' not in key
    if not c.symget(OUTPUT,1,15):
        assert 'advanceLead' not in key
    if not cmp_target:
        assert 'cmpPendingWork' not in key
        assert_zero_correction(c)
        assert not any(name=="Z" and value for name,value,_ in c.edges)
    else:
        assert c.symget("Printer::zMotion",4,12,signed=True)==cmp_target
    assert not set(key)&{"directExecutor","directEnergyPlan"}
    if queue_work_class(key)!="other":
        assert not wait and old_count
        return None
    assert not set(key)&{'motorWake','directionUpdate','advanceLead'}
    if wait or not old_count:
        assert 'queueExecutor' not in key
    if wait:
        if old_top<32768:
            assert cmp_target and sum(name=="Z" and value for name,value,_ in c.edges)==1
            return "cmpShort"
        return "longChunk"
    if not old_count:
        # A stable CMP may split the idle delay, but its continuation
        # consumes no nominal idle tick. The full period still applies.
        assert cmp_target or final_top>=3000
        return "idleTail"
    # Includes the final physical slot when retirement is deferred by
    # non-Advance E debt. Do not equate every such vector with zero slots.
    assert final_top>=512
    return "eWait"


def prepare_chain(mod,img,segments,maximum,join_rate,ratio,advance,interval):
    # Each tuple is (primary slots, E slots, E sign, prepared Q16 gain).
    units=1<<23
    ratio_units=round(ratio*units)
    assert 2<=len(segments)<=pl.QUEUE_CAPACITY and 0<=ratio_units<=units
    assert ratio_units/units==ratio
    assert img.sizes["Printer::extrusionCompensation"]==8
    assert 0<join_rate<=maximum
    accel=PREPARED_ACCELERATION
    kw=dict(owner=1,rate=maximum,n=1,phase="cruise",advance=advance,
            ratio=ratio,zcor=0,negative=False,tool=0)
    def seed(n,e):
        return mod.setup(img,delta=(n,0,0,e),remaining=n,**kw)
    c,_,base,_,o=seed(*segments[0][:2])
    assert o==pl.SLOT_SIZE-103 and base==img.addr("PrintLine::queue")
    assert img.sizes["PrintLine::queue"]==pl.QUEUE_SIZE and img.sizes[OUTPUT]==17
    for i,(n,e,sign,gain) in enumerate(segments):
        assert 1<=n and 0<=e<=n and sign in (-1,1) and 0<=gain<=32768
        assert advance or not gain
        assert gain<=16384 or maximum<=31250
        # Synthetic reverse-with-lead stress cases are retained. A real
        # positive material request may also have no integer base steps.
        addr=base+pl.SLOT_SIZE*i
        if i:
            d,_,a,_,_=seed(n,e)
            c.mem[addr:addr+pl.SLOT_SIZE]=d.mem[a:a+pl.SLOT_SIZE]
        assert c.get(addr+pl.REMAINING,4)==n
        assert c.get(addr+pl.V_MAX,2)==maximum
        assert c.get(addr+3)&0x70==0x10  # X-only XYZ geometry
        assert bool(c.get(addr+3)&128)==bool(e)
        if sign<0:c.put(addr+3,c.get(addr+3)&~8)
        c.put(addr+pl.ACCELERATION,accel,4)
        c.put(addr+pl.V_START,join_rate if i else 0,2)
        c.put(addr+pl.V_END,join_rate if i+1<len(segments) else 0,2)
        c.put(addr+pl.ADVANCE,gain,2)
    q=base+pl.QUEUE_METADATA
    c.put(q,0,2);c.put(q+2,0);c.put(q+3,len(segments)%pl.QUEUE_CAPACITY);c.put(q+4,len(segments))
    c.symput("motorWake",31,1,4);c.symput("motorWake",31,1,5)
    c.symput("StepExecutor::directionOwner",0)
    c.symput("StepExecutor::queuedRate",0,2)
    c.symput("Printer::pause",0,1,0)
    c.symput("stepperWait",0,4)
    c.symput("Printer::digitCompensation",0,2,21)
    c.symput(OUTPUT,0,2);c.symput(OUTPUT,0,2,2)
    c.symput(OUTPUT,interval,4,5);c.symput(OUTPUT,interval,4,9)
    c.symput(OUTPUT,0,1,13);c.symput(OUTPUT,int(advance),1,15)
    c.mem[0x6e]=5;c.put(0x88,3000,2)
    assert_zero_correction(c)
    return c,base,q


def joint_chain_trial(mod,img,segments,maximum,join_rate,ratio,advance,late,interval,
                      scale_changes=(),ratio_changes=(),initial_remainder=0,*,path_charge):
    units=1<<23
    ratio_units=round(ratio*units)
    initial_ratio_units=ratio_units
    assert type(initial_remainder) is int and 0<=initial_remainder<units
    c,base,q=prepare_chain(mod,img,segments,maximum,join_rate,ratio,advance,interval)
    debt_addr=img.addr(OUTPUT)
    now=t1_due=0;e_due=None;entry=t1_elapsed=0
    visible_due=None
    stores=[];partial=set();before_word=0
    original_read=c.read;original_write=c.write
    def read(addr):
        if c.timer_live and addr==0x84:
            c.tcnt_latch=t1_elapsed+c.cy
            assert c.tcnt_latch<61001
            return c.tcnt_latch&255
        if c.timer_live and addr==0x85:return c.tcnt_latch>>8
        value=original_read(addr)
        if addr==0x35 and visible_due is not None and entry+c.cy>=visible_due:value|=2
        return value
    def write(addr,value):
        nonlocal visible_due,before_word
        if addr==0x35 and value&2:visible_due=None
        if debt_addr<=addr<debt_addr+2:
            assert not c.flag(7) and addr not in partial
            if not partial:before_word=c.get(debt_addr,2,signed=True)
            partial.add(addr)
        original_write(addr,value)
        if len(partial)==2:
            change=c.get(debt_addr,2,signed=True)-before_word
            if change:stores.append((entry+c.cy,change))
            partial.clear()
    c.read=read;c.write=write
    slots=[0]*len(segments);nominal=[0]*len(segments)
    requests=deque();periods=[];base_times=[];joins=[];primary_rises=[]
    observed_slot_floors=[];extra_lead_updates=0
    minimum_periods=[None]*len(segments)
    net_base=net_e=0;max_pending=max_age=cancelled=0
    ecmp_remainder=initial_remainder
    signed_ratio_sum=initial_remainder
    c.symput("Printer::extrusionCompensation",initial_remainder,4,4)
    min_pending=max_signed_pending=0
    min_base_residual=max_base_residual=0
    max_held_age=0;held_observations=0
    assert c.symget("Printer::extrusionCompensation",4,4,signed=True)==initial_remainder
    assert c.symget("Printer::extrusionCompensation",4,signed=True)==initial_ratio_units
    publications=[];services=[];motion=[];rises=[];changes=[];alignments=[];response_waits=[]
    due_scales={(idx,slot):scale for idx,slot,scale in scale_changes}
    assert len(due_scales)==len(scale_changes)
    assert all(0<=idx<len(segments) and 0<=slot<segments[idx][0] and
               (scale==0 or 1024<=scale<=20480) for (idx,slot),scale in due_scales.items())
    due_ratios={(idx,slot):value for idx,slot,value in ratio_changes}
    assert len(due_ratios)==len(ratio_changes)
    assert all(0<=idx<len(segments) and 0<=slot<segments[idx][0] and
               type(value) is int and 0<=value<=units for (idx,slot),value in due_ratios.items())
    ratio_publications=[];motion_classes=[];other_reasons=[]
    max_e_response=max_outstanding_age=0
    min_anchor_slack=None
    retries=retirement_waits=overlap=0
    t1_calls=e_calls=0;last_rise=last_fall=None
    while c.get(q+4) or c.mem[0x6e]&2:
        assert t1_calls+e_calls<20000,(img.board,segments,late,slots)
        # One resumed NOP after RETI; no foreground work is simulated.
        if t1_calls+e_calls:now+=1
        available=e_due+late if e_due is not None else t1_due
        now=max(now,min(t1_due,available))
        number=17 if t1_due<=now else 21
        entry=now
        before_pending=c.symget(OUTPUT,2,signed=True)
        before_lead=c.symget(OUTPUT,2,2,signed=True)
        before_direction=c.symget(OUTPUT,1,13,signed=True)
        old_active=c.get(q,2);old_count=c.get(q+4)
        idx=(old_active-base)//pl.SLOT_SIZE if old_active else None
        before_left=c.get(old_active+pl.REMAINING,4) if old_active else None
        if number==17 and idx is not None and (idx,slots[idx]) in due_scales:
            scale=due_scales.pop((idx,slots[idx]))
            c.symput("Printer::digitCompensation",scale,2,21)
            changes.append(entry)
        if number==17 and idx is not None and (idx,slots[idx]) in due_ratios:
            # Same atomic ratio word as the real foreground owner; no
            # claim about publication latency or geometry admission.
            ratio_units=due_ratios.pop((idx,slots[idx]))
            c.symput("Printer::extrusionCompensation",ratio_units,4)
            ratio_publications.append(entry)
        before_errors=bytes(c.mem[img.addr("StepExecutor::stepErrors")+16:img.addr("StepExecutor::stepErrors")+32])
        period=c.symget("StepExecutor::stepIntervalTicks",4)
        wait=c.symget("stepperWait",4)
        stores.clear();assert not partial
        c.timeline=[];c.edges=[];c.calls=[];c.timer_writes=[]
        c.timer0_counter_samples=[];c.cy=5;c.sreg=0
        c.timer0_phase=(entry//64)&255;c.timer0_prescaler_phase=entry%64
        c.timer0_reads=0;c.timer0_flag_cleared_at_wrap=0
        c.timer_live=number==17;visible_due=e_due
        if number==17:
            t1_elapsed=entry-t1_due;old_top=c.get(0x88,2)
            assert t1_elapsed<=old_top
            c.mem[0x6f]=2;c.mem[0x36]=0;t1_calls+=1
        else:
            assert e_due is not None and entry>=e_due+late and c.mem[0x6e]&2
            c.mem[0x35]&=~2;visible_due=None;e_calls+=1
        prior_mask, prior_ocr = c.mem[0x6e], c.mem[0x47]
        c.run(number*4)
        assert c.sp==0x21ff and not c.return_stack and not partial
        now=entry+c.cy
        if number==17:
            motion.append((entry,now))
            motion_classes.append(path_charge.classify(c.timeline,c.cy))
        else:
            services.append((entry,now))
            max_e_response=max(max_e_response,entry-e_due)
            if entry>e_due:response_waits.append((e_due,entry))
        pending=c.symget(OUTPUT,2,signed=True);lead=c.symget(OUTPUT,2,2,signed=True)
        direction=c.symget(OUTPUT,1,13,signed=True)
        if direction!=before_direction:
            assert number==21 and direction in (-1,1)
            alignments.append((entry,direction))
        e_due = serial_e_deadline(c, number, entry, prior_mask, prior_ocr, e_due)
        if number==17:
            top=old_top;hi=top>>8
            for t,a,v in c.timer_writes:
                if a==0x89:
                    assert t+t1_elapsed<top+1;hi=v
                elif a==0x88:
                    assert t+t1_elapsed<top+1
                    top=(hi<<8)|v;assert t+t1_elapsed<=top
            assert top==c.get(0x88,2) and t1_elapsed+c.cy<top+1
            other_reasons.append(other_queue_reason(c,motion_classes[-1][0],wait,old_count,old_top,top))
            t1_due+=top+1
            assert not any(name.startswith("E") for name,_,_ in c.edges)
            new_active=c.get(q,2);new_count=c.get(q+4)
            count=before_left-c.get(old_active+pl.REMAINING,4) if old_active else 0
            assert count in (0,1)
            assert sum(name=="X" and value for name,value,_ in c.edges)==count
            base_add=0
            if count:
                rise,=[entry+t for name,value,t in c.edges if name=='X' and value]
                primary_rises.append(rise)
                n,e,sign,_=segments[idx]
                slots[idx]+=1;assert slots[idx]<=n
                expected=(slots[idx]*e+n-1)//n
                due=expected-nominal[idx];assert due in (0,1)
                nominal[idx]=expected
                assert period>0
                periods.append(period)
                minimum_periods[idx]=period if minimum_periods[idx] is None else min(minimum_periods[idx],period)
                if due:
                    assert advance or not before_pending
                    # Independent signed fixed-point conservation oracle.
                    ecmp_sign=mod.ecmp_sign(img.board,sign)
                    signed_ratio_sum+=ecmp_sign*ratio_units
                    extra,ecmp_remainder=divmod(ecmp_remainder+ecmp_sign*ratio_units,units)
                    assert extra in (0,ecmp_sign)
                    base_add=sign+extra
                elif before_pending and not advance:overlap+=1
            elif old_active and before_pending and not advance and not wait:
                if before_left:
                    retries+=1
                    assert bytes(c.mem[img.addr("StepExecutor::stepErrors")+16:img.addr("StepExecutor::stepErrors")+32])==before_errors
                else:retirement_waits+=1
            if new_count<old_count:
                assert old_active and new_count==old_count-1 and slots[idx]==segments[idx][0]
                if idx+1<len(segments):
                    assert new_active==old_active+pl.SLOT_SIZE
                    assert c.symget("StepExecutor::queuedRate",2)==join_rate
                    joins.append(dict(afterSegment=idx,entryRate=join_rate,oldPending=before_pending,
                                      sameVectorAsFinalSlot=bool(count)))
                else:assert not new_active
            product=0
            if new_active and advance:
                new_idx=(new_active-base)//pl.SLOT_SIZE
                product=segments[new_idx][3]*c.symget("StepExecutor::queuedRate",2)
            # No nested E service can intervene between base and lead. A wait
            # without a contact or owner change must retain the previous lead.
            expected_lead=(projected_lead(product,before_lead,before_pending+base_add)
                           if count or old_active!=new_active else before_lead)
            assert lead==expected_lead,(img.board,idx,count,lead,expected_lead)
            lead_add=lead-before_lead
            if count:observed_slot_floors.append(product>>16)
            elif lead_add:extra_lead_updates+=1
            expected=[(1 if base_add>0 else -1)]*abs(base_add)+([lead_add] if lead_add else [])
            assert [v for _,v in stores]==expected,(img.board,idx,count,stores,expected)
            net_base+=base_add
            if base_add:
                first=stores[0][0];last=stores[abs(base_add)-1][0]
                if base_times:
                    previous_slot,_,previous_last=base_times[-1]
                    nominal_gap=sum(periods[previous_slot:len(periods)])
                    slack=first-previous_last-nominal_gap
                    assert slack>=0,(img.board,idx,first-previous_last,nominal_gap)
                    min_anchor_slack=slack if min_anchor_slack is None else min(min_anchor_slack,slack)
                base_times.append((len(periods),first,last))
            for j,(stamp,delta) in enumerate(stores):
                publications.append((stamp,delta,"base" if j<abs(base_add) else "lead"))
                if requests:max_outstanding_age=max(max_outstanding_age,stamp-requests[0][1])
                sign=1 if delta>0 else -1
                for _ in range(abs(delta)):
                    if requests and requests[-1][0]!=sign:
                        requests.pop();cancelled+=1
                    else:requests.append((sign,stamp))
                    max_pending=max(max_pending,len(requests))
        else:
            assert lead==before_lead
            edges=[(s,entry+t) for p,s,t in c.edges if p=="E0"]
            assert not any(p in ("X","Y","Z","E1") for p,_,_ in c.edges)
            assert [s for s,_ in edges]==([1,0] if pending!=before_pending else [])
            if edges:
                sign=1 if before_pending>0 else -1
                assert pending==before_pending-sign and [v for _,v in stores]==[-sign]
                assert (c.mem[0x22]>>6)&1==int(sign>0)
                rise,fall=edges[0][1],edges[1][1]
                assert fall-rise>=31
                if last_rise is not None:assert rise-last_rise>=interval*64 and rise-last_fall>=31
                last_rise,last_fall=rise,fall
                rises.append(rise)
                publications.extend((t,v,"service") for t,v in stores)
                request_sign,stamp=requests.popleft()
                assert request_sign==sign and rise>=stamp
                max_age=max(max_age,rise-stamp);net_e+=sign
            else:assert not stores
        if requests:max_outstanding_age=max(max_outstanding_age,now-requests[0][1])
        assert c.symget("Printer::extrusionCompensation",4,signed=True)==ratio_units
        assert c.symget("Printer::extrusionCompensation",4,4,signed=True)==ecmp_remainder
        assert pending==net_base+lead-net_e
        min_pending=min(min_pending,pending)
        max_signed_pending=max(max_signed_pending,pending)
        min_base_residual=min(min_base_residual,pending-lead)
        max_base_residual=max(max_base_residual,pending-lead)
        if advance and abs(pending)==1 and not c.mem[0x6e]&2:
            assert requests and c.symget(OUTPUT,1,13,signed=True)!=(1 if pending>0 else -1)
            held_observations+=1
            max_held_age=max(max_held_age,now-requests[0][1])
        assert len(requests)==abs(pending)
        if requests:assert requests[0][0]==(1 if pending>0 else -1)
        if not advance:assert abs(pending)<=2
    assert not due_scales and not due_ratios,(img.board,due_scales,due_ratios)
    assert slots==[s[0] for s in segments] and nominal==[s[1] for s in segments]
    assert len(joins)==len(segments)-1 and len(base_times)==sum(nominal)
    signed_nominal=sum(e*sign for _,e,sign,_ in segments)
    if not ratio_changes:
        eligible=sum(e*mod.ecmp_sign(img.board,sign) for _,e,sign,_ in segments)
        assert signed_ratio_sum==initial_remainder+eligible*initial_ratio_units
    extra,remainder=divmod(signed_ratio_sum,units)
    assert net_base==signed_nominal+extra and ecmp_remainder==remainder
    assert c.symget("Printer::xyMotion",4,0,signed=True)==1000+sum(slots)
    assert c.symget("Printer::xyMotion",4,8,signed=True)==1000+sum(slots)
    assert lead==0 and e_due is None
    if requests:
        assert advance and abs(pending)==1
        assert c.symget(OUTPUT,1,13,signed=True)!=(1 if pending>0 else -1)
    else:assert net_e==net_base
    if last_rise is not None:assert now-last_rise>=interval*64
    epoch=signed_epoch_trace(publications,alignments)
    assert epoch["maximumAtomicPending"]==max_pending
    assert epoch["minimumAtomicBaseResidual"]<=min_base_residual
    assert epoch["maximumAtomicBaseResidual"]>=max_base_residual
    ratio_upper=max([initial_ratio_units]+[value for _,_,value in ratio_changes])
    assert all(v is not None for v in minimum_periods)
    # Minimum armed periods from this trace only. The arithmetic bound
    # applies independently to the entire prepared chain provided those
    # minima and anchor chronology are independently established.
    nominal_envelope=NominalChainEnvelope([(n,e,sign,p) for (n,e,sign,_),p
                                            in zip(segments,minimum_periods)])
    independent=PreparedQueueEnvelope(segments,maximum,PREPARED_ACCELERATION,advance,len(scale_changes),True,
                                      fixed_join_rate=join_rate if not scale_changes else None)
    if independent.fixed_profile is not None:
        assert periods==independent.fixed_profile[0],(img.board,'fixed arm periods',segments,maximum)
    if independent.fixed_leads is not None:
        assert extra_lead_updates==0
        assert observed_slot_floors==independent.fixed_leads,(img.board,'fixed lead floors',segments,maximum)
    assert all(p>=independent.period for p in minimum_periods)
    return dict(segments=segments,maximum=maximum,joinRate=join_rate,ratio=ratio,
                ratioUnits=initial_ratio_units,finalRatioUnits=ratio_units,
                initialEcmpRemainder=initial_remainder,finalEcmpRemainder=ecmp_remainder,
                signedEcmpNumerator=signed_ratio_sum,ratioChanges=list(ratio_changes),advance=advance,
                minimumSignedPending=min_pending,maximumSignedPending=max_signed_pending,
                minimumBaseResidual=min_base_residual,maximumBaseResidual=max_base_residual,
                heldSingletonObservations=held_observations,maximumObservedHeldAgeCycles=max_held_age,
                lateCycles=late,intervalTicks=interval,completedSlots=sum(slots),nominalESlots=sum(nominal),
                netBase=net_base,netPhysicalE=net_e,heldSingleton=pending,maximumPending=max_pending,
                maximumExactLagCycles=max_age,cancelledOppositePairs=cancelled,joins=joins,
                nominalDebtRetries=retries,retirementWaits=retirement_waits,overlapXYZSlots=overlap,
                compareAnchorGapChecks=max(0,len(base_times)-1),minimumCompareAnchorSlack=min_anchor_slack,
                scaleChanges=list(scale_changes),maximumObservedCompareResponseCycles=max_e_response,
                maximumObservedOutstandingAgeCycles=max(max_outstanding_age,max_age),
                oldestUndeliveredAgeAtEnd=now-requests[0][1] if requests else 0,
                signedEpochTrace=epoch,minimumObservedArmedPeriodBySegment=minimum_periods,
                observedPrimaryEdgeTiming=primary_edge_timing(periods,primary_rises,maximum),
                observedWindows=observed_windows(publications,services,motion,rises,changes,now,interval,
                    ratio_publications,motion_classes,path_charge.e_own,base_times,
                    ratio_upper,epoch["maximumObservedLead"],response_waits,alignments,nominal_envelope,independent,other_reasons=other_reasons),
                timer1Invocations=t1_calls,
                timer0Invocations=e_calls,elapsedCycles=now,releaseProof=False)

def replay_chains(mod,img,irq):
    path_charge=MotionPathCharge(irq)
    run=partial(joint_chain_trial,mod,img,path_charge=path_charge)
    interval=40 if img.board=="RF2000v2" else 36
    forward=((32,32,1,0),(32,7,1,0),(32,32,1,0))
    reverse=((32,32,1,0),(32,0,1,0),(32,32,-1,0))
    lead=((32,32,1,1310),(32,7,1,301),(32,32,1,1310))
    release=((32,32,1,1310),(32,0,1,0),(32,32,-1,0))
    rows=[run(chain,rate,1000,ratio,advance,late,interval)
            for chain,rate,ratio,advance,late in (
                (forward,1000,1,False,0),(forward,5000,1,False,0),
                (reverse,5000,1,False,17000),(reverse,1000,0,False,0),
                (lead,5000,1,True,0),(release,5000,1,True,17000))]
    # Three 0.5-step material requests, each over eight primary slots.
    # With -0.25 input carry their base counts are 0, 1, 0. At 35 ms
    # all three request the same Q16 pressure gain, including both tails.
    fractional=((8,0,1,143),(8,1,1,143),(8,0,1,143))
    rows.append(run(fractional,5000,1000,0,True,0,interval))
    # Foreground publication is modeled at an IRQ boundary, not a
    # DMS/ADC foreground timing proof. Real executor reads the scale.
    # Return to unity before each nonzero reserved join.
    schedule=((0,4,2048),(0,14,0),(1,4,3072),(1,16,0),(2,4,2048),(2,16,0))
    for chain,advance in ((reverse,False),(release,True),(lead,True)):
        rows.append(run(chain,5000,1000,1,advance,0,interval,schedule))
    # Diagnostic ratio only, NOT a proved production geometry bound.
    nominal_ratio=419430/(1<<23)
    dense=((192,192,1,0),(192,192,1,0),(192,192,1,0))
    dense_lead=((192,192,1,1310),(192,192,1,1310),(192,192,1,1310))
    mixed=((96,96,1,1310),(96,0,1,0),(96,31,-1,301),(96,96,-1,1310))
    for chain,advance in ((dense,False),(dense_lead,True),(mixed,True)):
        rows.append(run(chain,5000,1000,nominal_ratio,advance,0,interval))
    # Dynamic ECMP, including a publication in an E-free segment and
    # arbitrary normalized initial carry. Keep the 100% stress cases.
    dynamic=((32,32,1,0),(32,0,1,0),(32,17,-1,0),(32,32,1,0))
    ratios=((0,4,0),(0,14,419430),(1,4,1),(2,0,419430),
            (2,12,1),(3,0,419430),(3,16,0))
    for use_advance,carry in ((False,(1<<23)-1),(True,1)):
        rows.append(run(dynamic,1000,1000,nominal_ratio,
                    use_advance,0,interval,ratio_changes=ratios,initial_remainder=carry))
    # A held reverse singleton is not a finite-age service guarantee.
    held=((32,32,1,0),(32,1,-1,0),(64,0,1,0))
    for tail,final in (((),-1),(((32,1,-1,0),(32,0,1,0)),0),
                       (((32,1,1,0),(32,0,1,0)),0)):
        row=run(held+tail,1000,1000,0,True,0,interval)
        assert row["heldSingleton"]==final and row["heldSingletonObservations"]>0
        if tail and tail[0][2]>0:assert row["cancelledOppositePairs"]>=1
        rows.append(row)
    return rows
