#!/usr/bin/env python3
"""Linked follow-up to the independent cadence gate.

The exact same recovery images are executed, not a rebuilt host ramp.
Use the repository's existing linked instruction interpreter and nested
T0/RX/PWM/OVF/ADC event model. STEP edges, direct/nominal position,
arm energy and retry state are checked at vector boundaries.
Declared finite heater-off scenarios, not a powered lease/WCET or
hardware/motor qualification. Compare matches during a T1 ISR are
excluded by checking the live TOP at every write and RETI.
"""
import argparse
import importlib.util
import json
import math
import struct
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/"tools/task0032"))
from nested_e_linked import NestedE, initialize_rx, receiver_result
from peripheral_fixture import WarmPeripherals, ram_symbol
from usart_rx import UsartRx

BOARDS=("RF1000","RF2000","RF2000v2","RF2000-X44")

class GuardedWarmPeripherals(WarmPeripherals):
    """Keep the original batch-stamp oracle, classify other timer reads.

    The added XY phases may hit a two-cycle counter load in the watchdog
    or lease check, not only the ADC batch snapshot. Verify the actual
    linked read owner and the two possible values' admission predicate.
    Both latch orders are replayed if such a tie occurs; do not silently
    change the original shared task0032 peripheral fixture.
    """
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.other_read_ties=[]

    def read(self,addr,now,end,operation=None,pc=None):
        count=len(self.timer_read_ties)
        value=super().read(addr,now,end,operation,pc)
        if len(self.timer_read_ties)==count:return value
        assert len(self.timer_read_ties)==count+1
        tie=self.timer_read_ties[-1]
        assert pc is not None
        tie["readPc"]=hex(pc)
        owners=[name for name,start in self.c.img.symbols.items()
                if self.c.img.sizes.get(name,0) and start<=pc<start+self.c.img.sizes[name]
                and any(part in name for part in ("watchdogProgressLive(", "checkHeaterLeases(",
                        "synchronizeHeaterSamples(", "heaterClockSnapshot("))]
        assert len(owners)==1,(self.c.img.board,tie,owners)
        owner=owners[0]
        tie["readOwner"]=owner
        if "heaterClockSnapshot(" in owner:
            assert tie["timer"]==3
            # The original finish() validates batch publication.
            return value
        if "watchdogProgressLive(" in owner:
            assert tie["timer"]==5
            assert not self.t5.flags&2
            left=[(self.t5.ocr[0]-tie[k])&65535 for k in ("beforeClock","afterClock")]
            assert all(4<v<=12500 for v in left),(tie,left)
            tie["bothLive"]=True
        else:
            assert tie["timer"]==3 and not self.c.mem[0x71]
            duty=self.c.img.addr(self.names["requestedDuty"])
            assert not any(self.c.mem[duty:duty+self.c.img.sizes[self.names["requestedDuty"]]])
            tie["allHeatersOff"]=True
        # These loads are not ADC timestamps. Preserve evidence separately
        # and require the alternate order to produce the same motion/RX.
        self.other_read_ties.append(self.timer_read_ties.pop())
        return value

def warm_case(lt,mod,img,*,frames,warm,**kw):
    early=simulate(lt,mod,img,frames=frames,warm=warm,**kw)
    ties=early.get("otherReadTies",[])+early.get("batchReadTies",[])
    if ties:
        late=simulate(lt,mod,img,frames=frames,
                      warm=dict(warm,timer_read_order="late-after-clock"),**kw)
        for key in ("rises","energy","rows","rx","vectorCounts","retries","peripheralCounts"):
            assert early[key]==late[key],(img.board,"timer-latch order changes",key)
        early["alternateLatchOrder"]={"otherReadTies":late["otherReadTies"],
                                       "batchReadTies":late["batchReadTies"],
                                       "sameMotionAndRx":True}
    return early

def load(path,name):
    spec=importlib.util.spec_from_file_location(name,path)
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    return mod

def fbits(x):
    return int.from_bytes(struct.pack("<f",x),"little")

def prepare(mod,img,*,axis=2,distance=240,guard=96,scale=1280,accel=128000,rate=5000,jerk=.4):
    n=abs(distance)
    delta=tuple(n if i==axis else 0 for i in range(4))
    c,_,d,errors,off=mod.setup(img,owner=0,delta=delta,rate=rate,n=1,
                                phase="accel",advance=False,ratio=0,zcor=0,
                                negative=distance<0,remaining=n)
    assert off==-34 and img.sizes["PrintLine::direct"]==69 and img.sizes["StepExecutor::stepClocks"]==22
    c.symput("motorWake",31,1,4);c.symput("motorWake",31,1,5)
    z=img.addr("Printer::zMotion")
    if axis==2:
        motor,nominal,position,target=z,z+4,z+20,z+24
    else:
        xy=img.addr("Printer::xyMotion")
        assert img.sizes["Printer::xyMotion"]==36
        motor,nominal,position,target=xy+8+axis*4,xy+axis*4,xy+16+axis*8,xy+20+axis*8
        c.symput("Printer::flag3",3)
    c.put(target,distance,4)
    for name,value in (("axisMMPerSteps_",1/scale),("axisStepsPerMM_",scale),("maxFeedrate_",9 if axis==2 else 150)):
        c.symput("Printer::"+name,fbits(value),4,4*axis)
    c.symput("Printer::maxTravelAccelerationStepsPerSquareSecond_",accel,4,4*axis)
    c.symput("Printer::maxXYJerk_",fbits(10 if axis==2 else jerk),4)
    c.symput("Printer::maxZJerk_",fbits(jerk if axis==2 else .4),4)
    c.symput("Extruder::motionJerk_",fbits(10),4)
    c.mem[d:d+69]=bytes(69);c.put(d+68,1)
    addr=0x2000
    assert img.addr("__bss_end")<addr and addr+16<c.sp
    c.mem[addr:addr+16]=bytes(16);c.put(addr+4*axis,distance,4)
    c.setpair(24,addr);c.r[22]=c.r[20]=0
    c.r[16:20]=struct.pack("<f",rate/scale);c.r[14]=guard
    c.sreg=128;c.timer_live=False;c.run(img.find("PrintLine::prepareDirectMove("))
    assert c.get(d+68)==4 and c.get(d+64,4)==n and c.get(d+2)==axis
    assert c.get(d+1)&96==guard
    maximum,start,end=(c.get(d+o,2) for o in (56,58,60))
    assert 1<=maximum<=rate and rate-maximum<=1 and start==end
    assert abs(start-min(maximum,jerk*scale/2))<=1
    assert c.get(d+24,4)==maximum**2 and c.get(d+28,4)==end**2 and c.get(d+32,4)==2*accel
    # Guarded single-axis fixture; no stale E/queue owner.
    assert c.get(z+12,4)==c.get(z+16,4)==0
    clock=img.addr("StepExecutor::stepClocks")
    c.mem[clock+11:clock+22]=bytes(range(11))
    c.symput("StepExecutor::queuedRate",0,2)
    c.symput("StepExecutor::stepIntervalTicks",765432,4)
    c.symput("StepExecutor::queuedCadencePeriod",77,2)
    c.symput("StepExecutor::queuedCadenceScale",2048,2)
    return c,d,errors,z,clock,(maximum,start,end),(motor,nominal,position,target)

def open_switch(c,opened,axis):
    # Actual board maps: D31=PC6; RF1000 X/Y D3/D2=PE5/PE4;
    # RF2000 family X/Y D35/D37=PC2/PC0. All active low.
    if axis==2:port,mask=0x26,0x40
    elif c.img.board=="RF1000":port,mask=0x2c,(0x20 if axis==0 else 0x10)
    else:port,mask=0x26,(4 if axis==0 else 1)
    assert not c.mem[port+1]&mask
    if opened:c.mem[port]|=mask
    else:c.mem[port]&=~mask

def period_for(before,after,ceiling,accel):
    den=math.isqrt(before)+math.isqrt(after)
    if not den:den=math.isqrt(min(ceiling,accel))
    assert den
    return max(512,(32000000+den-1)//den)

def simulate(lt,mod,img,*,axis=2,distance=240,guard=96,scale=1280,accel=128000,rate=5000,
             jerk=.4,contact=None,cancel=None,late=None,warm=None,frames=()):
    c,d,errors,z,clock_addr,profile,locations=prepare(mod,img,axis=axis,distance=distance,guard=guard,
                                                      scale=scale,accel=accel,rate=rate,jerk=jerk)
    motor,nominal,position,target=locations
    step_pin="XYZ"[axis]
    n=abs(distance);sign=1 if distance>0 else -1
    maximum,start,end=profile;ceiling=maximum**2;exit_energy=end**2
    open_switch(c,guard!=64,axis)
    motor0=c.get(motor,4,signed=True);nominal0=c.get(nominal,4,signed=True)
    z0=bytes(c.mem[z:z+43]) if axis!=2 else None
    rx=UsartRx(list(frames),peripheral_first=True) if frames else None
    if rx:initialize_rx(c)
    peripheral=GuardedWarmPeripherals(c,**warm) if warm else None
    # These are finite diagnostic stop bounds, not asserted WCETs.
    nested=NestedE(c,False,rx=rx,rx_bounds=dict(own=256,prefix=128) if rx else None,peripherals=peripheral)
    now=due=0;rows=[];rises=[];energies=[];retries=[];actions=[]
    armed=None;period=None
    late_done=contact_done=cancel_done=False
    vector_count=0;phase_own={"acceleration":[],"plateau":[],"braking":[]}
    max_mask=0;max_vector=0;top_level={17:0,21:0,22:0,23:0,25:0}
    while c.get(d+68):
        assert vector_count<12000,(img.board,n,len(rises),now)
        if contact is not None and not contact_done and len(rises)==contact:
            open_switch(c,guard==64,axis);contact_done=True;actions.append(("contact",len(rises),now))
        if cancel is not None and not cancel_done and len(rises)==cancel[1]:
            if cancel[0]=="reference":
                if axis==2:c.put(z+41,0)
                else:c.symput("Printer::flag3",3&~(1<<axis))
            else:
                # The actual stopDirectMove publication: running -> stopping,
                # prepared -> prepared-cancelled. No fake motion retirement.
                assert c.get(d+68) in (4,6)
                c.put(d+68,8 if c.get(d+68)==6 else 10)
            cancel_done=True;actions.append((cancel[0],len(rises),now))
        if vector_count:now+=1
        while True:
            if rx:rx.advance(now)
            if peripheral:peripheral.advance(now)
            if due<=now:
                number=17;break
            if nested.due is not None and nested.due<=now:number=21;break
            if peripheral and peripheral.select() is not None:number=peripheral.select();break
            if rx and rx.pending:number=25;break
            now=min(t for t in (due,nested.due,rx.next_event if rx else None,
                                 peripheral.next_interrupt if peripheral else None) if t is not None)
        if number==17 and late is not None and not late_done and len(rises)==late[0]:
            assert not warm and not frames and armed is not None
            now+=late[1];late_done=True;actions.append(("entry-lateness",len(rises),now))
        entry=now;before_task=c.get(d+68);before_left=c.get(d+64,4)
        before_clock=bytes(c.mem[clock_addr:clock_addr+11]);before_err=bytes(c.mem[errors:errors+16])
        before_motor=c.get(motor,4,signed=True);before_pos=c.get(position,4,signed=True)
        old_top=c.get(0x88,2);old_wait=c.symget("stepperWait",4)
        elapsed=entry-due if number==17 else 0
        if number==17:
            assert elapsed<=old_top or not vector_count
            c.mem[0x36]=0;c.mem[0x6f]=2
        now=nested.run(number,entry,elapsed)
        vector_count+=1;top_level[number]+=1
        if number!=17:
            assert not any(pin in ("X","Y","Z") for pin,_,_ in c.edges)
            continue
        top=old_top;hi=top>>8
        for t,addr,v in c.timer_writes:
            if addr==0x89:
                assert t+elapsed<top+1 or (not rows and top==0)
                hi=v
            elif addr==0x88:
                assert t+elapsed<top+1 or (not rows and top==0)
                top=(hi<<8)|v
                assert t+elapsed<=top
        assert top==c.get(0x88,2) and elapsed+c.cy<top+1,(img.board,elapsed,c.cy,top)
        due+=top+1
        z_edges=[(v,entry+t) for pin,v,t in c.edges if pin==step_pin]
        assert [v for v,_ in z_edges] in ([],[1,0])
        assert all(pin==step_pin for pin,_,_ in c.edges)
        rise=z_edges[0][1] if z_edges else None
        active=c.get(d+68)
        own=c.cy-sum(x["end"]-x["start"] for x in nested.records+nested.rx_records+nested.peripheral_records)
        mask=max((b-a for a,b in lt.windows(c.timeline,c.cy)),default=0)
        max_mask=max(max_mask,mask);max_vector=max(max_vector,c.cy)
        if rise is not None:
            assert armed is not None and period is not None
            if rises:
                assert rise-rises[-1]>=period,(img.board,"early edge",len(rises),rise-rises[-1],period)
            assert z_edges[1][1]-rise>=31
            rises.append(rise);energies.append(armed)
            assert c.get(motor,4,signed=True)==before_motor+sign
            assert c.get(position,4,signed=True)==before_pos+sign
            phase="plateau" if armed==ceiling else ("acceleration" if len(energies)<2 or armed>=energies[-2] else "braking")
            phase_own[phase].append(own)
            if len(rises)==n:assert armed==exit_energy
        if active:
            assert c.get(d+64,4)==n-len(rises)
            if before_task==4 or rise is not None:
                # Final switch observation is intentionally not another arm.
                if len(rises)<n:
                    previous=start**2 if before_task==4 else armed
                    left=n-len(rises)
                    expected=min(ceiling,exit_energy+2*accel*(left-1),previous+2*accel)
                    assert abs(expected-previous)<=2*accel
                    expected_period=period_for(previous,expected,ceiling,accel)
                    assert c.get(clock_addr,4)==expected
                    assert c.get(clock_addr+8,2)==math.isqrt(expected)
                    assert c.symget("StepExecutor::guardedIntervalTicks",4)==expected_period
                    armed=expected;period=expected_period
            elif before_task==6 and not old_wait:
                # A rejected pulse must not advance any of the armed state.
                assert bytes(c.mem[clock_addr:clock_addr+11])==before_clock
                assert bytes(c.mem[errors:errors+16])==before_err
                assert c.get(motor,4,signed=True)==before_motor
                assert c.get(position,4,signed=True)==before_pos
                assert c.get(d+64,4)==before_left
                retries.append(dict(after=len(rises),entry=entry,top=top,period=period,own=own))
        assert c.get(nominal,4,signed=True)==nominal0
        assert c.get(motor,4,signed=True)==motor0+sign*len(rises)
        if z0 is not None:assert bytes(c.mem[z:z+43])==z0
        assert c.mem[clock_addr+11:clock_addr+22]==bytes(range(11))
        assert c.symget("StepExecutor::stepIntervalTicks",4)==765432
        assert c.symget("StepExecutor::queuedCadencePeriod",2)==77
        assert c.symget("StepExecutor::queuedCadenceScale",2)==2048
        rows.append(dict(pulse=len(rises),entry=entry,late=elapsed,rise=rise,own=own,elapsed=c.cy,top=top,mask=mask))
    expected=min(n,contact if contact is not None else n,cancel[1] if cancel is not None else n)
    assert len(rises)==expected,(img.board,len(rises),expected)
    assert c.get(position,4,signed=True)==c.get(target,4,signed=True)==sign*expected
    if guard!=96:
        match=contact is not None and contact<=n and (cancel is None or contact<cancel[1])
        assert (c.get(d+1)&96==96)==match
    if late:
        # A predictor may avoid the retry entirely; an edge gate must
        # still reject any early attempt. The previous failure was a
        # permanent chain of retries after a single delayed entry.
        assert late_done and [r["after"] for r in retries] in ([],[late[0]+1]),("late retry did not settle",img.board,late,retries)
        assert all(b-a==(16000000+maximum-1)//maximum+1 for a,b in zip(rises[late[0]+3:135],rises[late[0]+4:136])),("plateau not restored",img.board,axis)
    result=dict(axis=step_pin,profile=profile,pulses=len(rises),actions=actions,vectorCounts=top_level,
                maxTimer1Elapsed=max_vector,maxTimer1IclearSample=max_mask,
                phaseOwn={k:[min(v),max(v)] if v else None for k,v in phase_own.items()},
                retries=retries,rises=rises,energy=energies,rows=rows)
    if rx:
        result["rx"]=receiver_result(c,nested)
        assert not result["rx"]["lostByteIds"] and not result["rx"]["firmwareLossFlags"], (img.board, warm, result["rx"])
        assert result["rx"]["udrReads"]==len(frames) and nested.nested_rx_count>0
    if peripheral:
        result["peripheralCounts"]={str(v):len(peripheral.services[v]) for v in (22,23)}
        result["nestedPeripheralCounts"]=nested.nested_peripherals
        result["otherReadTies"]=peripheral.other_read_ties
        result["batchReadTies"]=peripheral.timer_read_ties
        assert all(result["peripheralCounts"].values()) and sum(nested.nested_peripherals.values())>0
    return result

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--fixture-witness",action="store_true",help="Reproduce the original RF2000 X/Y warm schedules only")
    args=parser.parse_args()
    lt=load(ROOT/"research/task0032-step-output/linked_timer1.py","guarded_linked_timer1")
    mod=lt.load_interpreter()
    result={"scope":__doc__,"boards":{}}
    with zipfile.ZipFile(args.candidate) as z:result["testedSha"]=json.loads(z.read("summary.json"))["sha"]
    for board in (("RF2000",) if args.fixture_witness else BOARDS):
        img=mod.Image(args.candidate,board)
        rows={}
        if args.fixture_witness:
            for axis,scale,accel in ((0,160,240000),(1,128,192000)):
                kw=dict(axis=axis,scale=scale,accel=accel,jerk=16)
                dcase=simulate(lt,mod,img,**kw)
                first=dcase["rises"][110]-616
                for phase in (0,63):
                    frames=[(first+phase+i*640,first+phase+i*640+616,65+i) for i in range(32)]
                    row=warm_case(lt,mod,img,frames=frames,
                        warm=dict(timer_phase=phase,adc_phase=37,timer3_counter=0,
                                  adc_start_tie="write-before-edge",timer_read_order="early-before-clock"),**kw)
                    rows[f'{"XY"[axis]}-warm-{phase}']=row
                    print("WITNESS",board,axis,phase,"first",first,
                          "other",row["otherReadTies"],"batch",row["batchReadTies"],
                          "alternate",row.get("alternateLatchOrder"),flush=True)
            assert any(r["otherReadTies"] for r in rows.values()),"original model failure not reproduced"
            result["boards"][board]=rows
            args.output.write_text(json.dumps(result,indent=2)+"\n")
            continue
        rows["distance"]=simulate(lt,mod,img)
        rows["late-entry"]=simulate(lt,mod,img,late=(110,1000))
        rows["low-jerk"]=simulate(lt,mod,img,jerk=.05)
        rows["zero-endpoint"]=simulate(lt,mod,img,distance=8,scale=13,accel=1300,rate=80,jerk=.05)
        assert rows["zero-endpoint"]["profile"][1:]==(0,0)
        for guard,direction,name in ((32,-1,"close"),(64,1,"open")):
            for contact in (0,1,119,120,None):
                rows[f"{name}-{contact}"]=simulate(lt,mod,img,distance=direction*120,guard=guard,contact=contact)
        for cut in (0,1,110,239,240):
            for reason in ("reference","stop"):
                rows[f"{reason}-{cut}"]=simulate(lt,mod,img,guard=64,cancel=(reason,cut))
        # Preserve the exact absolute event schedule which lost byte 4
        # on RF2000v2. Also exercise the current-image relative plateau
        # when its phase changes. Never hide a failure by shifting a burst.
        pinned=636984 if board=="RF1000" else 636965
        aligned=rows["distance"]["rises"][110]-616
        for label,first in (("warm",pinned),("aligned",aligned)):
            if label=="aligned" and first==pinned:continue
            for phase in (0,63):
                frames=[(first+phase+i*640,first+phase+i*640+616,65+i) for i in range(32)]
                rows[f"{label}-{phase}"]=warm_case(lt,mod,img,frames=frames,
                    warm=dict(timer_phase=phase,adc_phase=37,timer3_counter=0,
                              adc_start_tie="write-before-edge",timer_read_order="early-before-clock"))
        # Pure X/Y guards use the same physical deadline and energy law.
        # Distinct calibrations ensure no accidental reuse of Z or X scale.
        for axis,scale,accel in ((0,160,240000),(1,128,192000)):
            kw=dict(axis=axis,scale=scale,accel=accel,jerk=16)
            prefix="XY"[axis]
            rows[prefix+"-distance"]=simulate(lt,mod,img,**kw)
            dcase=rows[prefix+"-distance"]
            expected=(16000000+dcase["profile"][0]-1)//dcase["profile"][0]+1
            r=dcase["rises"]
            assert all(b-a==expected for a,b in zip(r[105:135],r[106:136])),(board,prefix,"isolated plateau")
            rows[prefix+"-late"]=simulate(lt,mod,img,late=(110,1000),**kw)
            for guard,direction,name in ((32,-1,"close"),(64,1,"open")):
                for contact in (0,1,119,120,None):
                    rows[f"{prefix}-{name}-{contact}"]=simulate(lt,mod,img,distance=direction*120,guard=guard,contact=contact,**kw)
            for cut in (0,1,110,239,240):
                for reason in ("reference","stop"):
                    rows[f"{prefix}-{reason}-{cut}"]=simulate(lt,mod,img,guard=64,cancel=(reason,cut),**kw)
            first=r[110]-616
            for phase in (0,63):
                frames=[(first+phase+i*640,first+phase+i*640+616,65+i) for i in range(32)]
                rows[f"{prefix}-warm-{phase}"]=warm_case(lt,mod,img,frames=frames,
                    warm=dict(timer_phase=phase,adc_phase=37,timer3_counter=0,
                              adc_start_tie="write-before-edge",timer_read_order="early-before-clock"),**kw)
        result["boards"][board]=rows
        args.output.write_text(json.dumps(result,indent=2)+"\n")
        for key,row in rows.items():
            if key=="distance" or key.endswith("-distance") or "warm-" in key or key.startswith("aligned-"):
                print("METRIC",board,key,json.dumps(dict(
                    pulses=row["pulses"],retries=len(row["retries"]),
                    edgeSpan=row["rises"][-1]-row["rises"][0],
                    exclusiveCycles=sum(v["own"] for v in row["rows"]),
                    maxVector=row["maxTimer1Elapsed"],maxMask=row["maxTimer1IclearSample"],
                    phaseOwn=row["phaseOwn"],
                    fifoSlack=row.get("rx",{}).get("fifo2Certificate",{}).get("minimumObservedPairSlackCycles"))),flush=True)
        print(board, len(rows), "linked cases PASS; late retry", rows["late-entry"]["retries"],
              "warm nested",[(x["rx"]["nestedRxInvocations"],x["nestedPeripheralCounts"],len(x["retries"])) for k,x in rows.items() if k.startswith(("warm-","aligned-"))],
              "max vector",max(r["maxTimer1Elapsed"] for r in rows.values()),flush=True)
if __name__=="__main__":main()
