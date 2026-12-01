#!/usr/bin/env python3
"""Continuous reserved queue joins with real T1 and T0A, serial IRQ model.

No nested service, foreground publication, or release claim. All queue
slots are prepared before starting. Never inject physical E deliveries.
"""
from collections import deque
import math

OUTPUT="Printer::extrusionOutput"

def joint_chain_trial(mod,img,segments,maximum,join_rate,ratio,advance,late,interval):
    # Each tuple is (primary slots, E slots, E sign, prepared Q16 gain).
    assert 2<=len(segments)<=24 and ratio in (0,1)
    assert 0<join_rate<=maximum
    accel=228570
    kw=dict(owner=1,rate=maximum,n=1,phase="cruise",advance=advance,
            ratio=ratio,zcor=0,negative=False,tool=0)
    def seed(n,e):
        return mod.setup(img,delta=(n,0,0,e),remaining=n,**kw)
    c,_,base,_,o=seed(*segments[0][:2])
    assert o==-10 and base==img.addr("PrintLine::queue")
    assert img.sizes["PrintLine::queue"]==2237 and img.sizes[OUTPUT]==17
    for i,(n,e,sign,gain) in enumerate(segments):
        assert 1<=n and 0<=e<=n and sign in (-1,1) and 0<=gain<=16384
        assert advance or not gain
        assert e or not gain
        addr=base+93*i
        if i:
            d,_,a,_,_=seed(n,e)
            c.mem[addr:addr+93]=d.mem[a:a+93]
        assert c.get(addr+88,4)==n
        assert bool(c.get(addr+3)&128)==bool(e)
        if sign<0:c.put(addr+3,c.get(addr+3)&~8)
        c.put(addr+64,accel,4)
        c.put(addr+82,join_rate if i else 0,2)
        c.put(addr+84,join_rate if i+1<len(segments) else 0,2)
        c.put(addr+86,gain,2)
    q=base+24*93
    c.put(q,0,2);c.put(q+2,0);c.put(q+3,len(segments));c.put(q+4,len(segments))
    c.symput("motorWake",31,1,4);c.symput("motorWake",31,1,5)
    c.symput("StepExecutor::directionOwner",0)
    c.symput("StepExecutor::queuedRate",0,2)
    c.symput("Printer::pause",0,1,0)
    c.symput("stepperWait",0,4)
    c.symput("Printer::digitCompensation",0,2,22)
    c.symput(OUTPUT,0,2);c.symput(OUTPUT,0,2,2)
    c.symput(OUTPUT,interval,4,5);c.symput(OUTPUT,interval,4,9)
    c.symput(OUTPUT,0,1,13);c.symput(OUTPUT,int(advance),1,15)
    c.mem[0x6e]=5;c.put(0x88,3000,2)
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
    requests=deque();periods=[];base_times=[];joins=[]
    net_base=net_e=0;max_pending=max_age=cancelled=0
    retries=retirement_waits=overlap=0
    t1_calls=e_calls=0;last_rise=last_fall=None
    while c.get(q+4) or c.mem[0x6e]&2:
        assert t1_calls+e_calls<20000,(img.board,segments,late,slots)
        available=e_due+late if e_due is not None else t1_due
        now=max(now,min(t1_due,available))
        number=17 if t1_due<=now else 21
        entry=now
        before_pending=c.symget(OUTPUT,2,signed=True)
        before_lead=c.symget(OUTPUT,2,2,signed=True)
        old_active=c.get(q,2);old_count=c.get(q+4)
        idx=(old_active-base)//93 if old_active else None
        before_left=c.get(old_active+88,4) if old_active else None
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
        c.run(number*4)
        assert c.sp==0x21ff and not c.return_stack and not partial
        now=entry+c.cy
        pending=c.symget(OUTPUT,2,signed=True);lead=c.symget(OUTPUT,2,2,signed=True)
        writes=[(t,v) for t,a,v in c.timer_writes if a==0x47]
        if writes:
            assert len(writes)==len(c.timer0_counter_samples)==1
            sample,counter=c.timer0_counter_samples[0]
            clear,=[t for t,a,v in c.timer_writes if a==0x35 and v==2]
            assert sample<=writes[0][0]<=clear and clear-sample<65
            ticks=(writes[0][1]-counter)&255
            assert 2<=ticks<=255
            e_due=((entry+sample)//64+ticks)*64
            assert entry+clear<e_due
        elif not c.mem[0x6e]&2:e_due=None
        else:assert number==17 and e_due is not None
        if number==17:
            top=old_top;hi=top>>8
            for t,a,v in c.timer_writes:
                if a==0x89:
                    assert t+t1_elapsed<top+1;hi=v
                elif a==0x88:
                    assert t+t1_elapsed<top+1
                    top=(hi<<8)|v;assert t+t1_elapsed<=top
            assert top==c.get(0x88,2) and t1_elapsed+c.cy<top+1
            t1_due+=top+1
            assert not any(name.startswith("E") for name,_,_ in c.edges)
            new_active=c.get(q,2);new_count=c.get(q+4)
            count=before_left-c.get(old_active+88,4) if old_active else 0
            assert count in (0,1)
            assert sum(name=="X" and value for name,value,_ in c.edges)==count
            base_add=0
            if count:
                n,e,sign,_=segments[idx]
                slots[idx]+=1;assert slots[idx]<=n
                expected=(slots[idx]*e+n-1)//n
                due=expected-nominal[idx];assert due in (0,1)
                nominal[idx]=expected
                periods.append(period)
                if due:
                    assert advance or not before_pending
                    base_add=sign*(1+ratio)
                elif before_pending and not advance:overlap+=1
            elif old_active and before_pending and not advance and not wait:
                if before_left:
                    retries+=1
                    assert bytes(c.mem[img.addr("StepExecutor::stepErrors")+16:img.addr("StepExecutor::stepErrors")+32])==before_errors
                else:retirement_waits+=1
            if new_count<old_count:
                assert old_active and new_count==old_count-1 and slots[idx]==segments[idx][0]
                if idx+1<len(segments):
                    assert new_active==old_active+93
                    assert c.symget("StepExecutor::queuedRate",2)==join_rate
                    joins.append(dict(afterSegment=idx,entryRate=join_rate,oldPending=before_pending,
                                      sameVectorAsFinalSlot=bool(count)))
                else:assert not new_active
            expected_lead=0
            if new_active and advance:
                new_idx=(new_active-base)//93
                expected_lead=(segments[new_idx][3]*c.symget("StepExecutor::queuedRate",2))>>16
            assert lead==expected_lead,(img.board,idx,count,lead,expected_lead)
            lead_add=lead-before_lead
            expected=[(1 if base_add>0 else -1)]*abs(base_add)+([lead_add] if lead_add else [])
            assert [v for _,v in stores]==expected,(img.board,idx,count,stores,expected)
            net_base+=base_add
            if base_add:
                first=stores[0][0];last=stores[abs(base_add)-1][0]
                if base_times:
                    previous_slot,_,previous_last=base_times[-1]
                    nominal_gap=sum(periods[previous_slot:len(periods)])
                    assert first-previous_last>=nominal_gap,(img.board,idx,first-previous_last,nominal_gap)
                base_times.append((len(periods),first,last))
            for stamp,delta in stores:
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
                request_sign,stamp=requests.popleft()
                assert request_sign==sign and rise>=stamp
                max_age=max(max_age,rise-stamp);net_e+=sign
            else:assert not stores
        assert pending==net_base+lead-net_e
        assert len(requests)==abs(pending)
        if requests:assert requests[0][0]==(1 if pending>0 else -1)
        if not advance:assert abs(pending)<=2
    assert slots==[s[0] for s in segments] and nominal==[s[1] for s in segments]
    assert len(joins)==len(segments)-1 and len(base_times)==sum(nominal)
    assert net_base==sum(e*sign*(1+ratio) for _,e,sign,_ in segments)
    assert c.symget("Printer::xyMotion",4,0,signed=True)==1000+sum(slots)
    assert c.symget("Printer::xyMotion",4,8,signed=True)==1000+sum(slots)
    assert lead==0 and e_due is None
    if requests:
        assert advance and abs(pending)==1
        assert c.symget(OUTPUT,1,13,signed=True)!=(1 if pending>0 else -1)
    else:assert net_e==net_base
    if last_rise is not None:assert now-last_rise>=interval*64
    return dict(segments=segments,maximum=maximum,joinRate=join_rate,ratio=ratio,advance=advance,
                lateCycles=late,intervalTicks=interval,completedSlots=sum(slots),nominalESlots=sum(nominal),
                netBase=net_base,netPhysicalE=net_e,heldSingleton=pending,maximumPending=max_pending,
                maximumExactLagCycles=max_age,cancelledOppositePairs=cancelled,joins=joins,
                nominalDebtRetries=retries,retirementWaits=retirement_waits,overlapXYZSlots=overlap,
                compareAnchorGapChecks=max(0,len(base_times)-1),timer1Invocations=t1_calls,
                timer0Invocations=e_calls,elapsedCycles=now,releaseProof=False)

def replay_chains(mod,img):
    interval=40 if img.board=="RF2000v2" else 36
    forward=((32,32,1,0),(32,7,1,0),(32,32,1,0))
    reverse=((32,32,1,0),(32,0,1,0),(32,32,-1,0))
    lead=((32,32,1,1310),(32,7,1,301),(32,32,1,1310))
    release=((32,32,1,1310),(32,0,1,0),(32,32,-1,0))
    return [joint_chain_trial(mod,img,chain,rate,1000,ratio,advance,late,interval)
            for chain,rate,ratio,advance,late in (
                (forward,1000,1,False,0),(forward,5000,1,False,0),
                (reverse,5000,1,False,17000),(reverse,1000,0,False,0),
                (lead,5000,1,True,0),(release,5000,1,True,17000))]
