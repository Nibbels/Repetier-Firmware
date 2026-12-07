#!/usr/bin/env python3
"""Actual linked ramp preparation and saturating time-gain replay.

Checks exact representation and elapsed-phase arithmetic. An infeasible
entry/exit pair is reported, not silently counted as a valid motion plan.
No concurrent peripheral timing or global release claim.
"""
import argparse
import printline_layout as pl
import importlib.util
import itertools
import json
import math
import random
import re
import struct
import tempfile
from pathlib import Path

def f32(x):
    try:
        return struct.unpack("<f",struct.pack("<f",x))[0]
    except OverflowError:
        return math.copysign(math.inf,x)

def prepared(full,start,end,maximum,accel,remaining):
    inv=f32(1.0/full)
    def rate(x):
        r=f32(maximum*f32(x*inv))
        return 0 if not math.isfinite(r) or r<=0 else min(maximum,int(r))
    s,e=rate(start),rate(end)
    a=0 if s==maximum else (maximum*maximum-s*s)//(2*accel)+1
    d=0 if e==maximum else (maximum*maximum-e*e)//(2*accel)+1
    excess=max(0,a+d-remaining)
    ra=max(excess-d,min(a,(excess+1)//2))
    return (s,e,a-ra,d-(excess-ra)),abs(s*s-e*e)<=2*accel*remaining

def quantized_cap(anchor,requested,inverse,maximum,accel,remaining):
    # Independent wide-integer energy oracle. Bisection covers the entire
    # positive binary32 interval; no production sqrt estimate or bracket.
    def raw(x):
        return struct.unpack("<I",struct.pack("<f",x))[0]
    def real(x):
        return struct.unpack("<f",struct.pack("<I",x))[0]
    def rate(x):
        return min(maximum,int(f32(maximum*f32(x*inverse))))
    allowed=rate(anchor)**2+2*accel*remaining
    lo,hi=raw(anchor),raw(requested)
    if rate(requested)**2<=allowed:
        return hi
    assert lo<hi
    while hi-lo>1:
        mid=(lo+hi)//2
        if rate(real(mid))**2<=allowed:
            lo=mid
        else:
            hi=mid
    return lo

def linked_caps(img,mod):
    # The first five arguments occupy r25..r8. The sixth (uint32_t
    # remaining) is on the caller's stack. #1576 disassembly on all four
    # boards confirms the callee loads Y+54..57 after 18 saved registers,
    # 32 frame bytes and the three-byte return address. Model a real caller
    # rather than inventing additional argument registers.
    name="MotionNumericDomain::limitProfileSpeed(float, float, float, unsigned int, unsigned long, unsigned long)"
    # The internal lambda also contains the function name; require the
    # actual externally callable symbol rather than a substring match.
    clones=[n for n in img.symbols if re.fullmatch(re.escape(name)+r" \[clone \.constprop\.\d+\]",n)]
    rest_name="MotionNumericDomain::limitRestProfileSpeed(float, float, unsigned int, unsigned long, unsigned long, unsigned int&)"
    rest=rest_name in img.symbols
    specialized=not rest and name not in img.symbols
    if rest:
        assert name not in img.symbols and not clones
        name=rest_name
    elif specialized:
        assert len(clones)==1,clones
        name=clones[0]
    else:
        assert not clones
    assert img.sizes[name] and img.symbols[name]<0x40000
    pc=img.symbols[name]
    rng=random.Random(3201575)
    cases=[(7.2,4.,7.2,1151,100000,1),
           (32.,4.,32.,4000,40000,48),
           (32.,32.,4.,4000,40000,48),
           (1.,.00001,1.,65535,62,1),
           (1.,.9999,1.,65535,62,1),
           (1.,.00001,1.,65535,1023999000,2147483647)]
    for i in range(128):
        full=math.ldexp(.5+rng.random()*.5,rng.randrange(-19,17))
        maximum=rng.randrange(1,65536)
        accel=rng.randrange(62,1<<rng.randrange(7,30))
        accel=min(accel,1023999999)
        remaining=rng.randrange(1,17) if i&1 else rng.randrange(1,2147483648)
        cases.append((full,full*rng.uniform(.0001,1.),full*rng.uniform(.0001,1.),
                      maximum,accel,remaining))
    if rest:
        cases.append((1.,0.,0.,65535,62,1))
    rows=[]
    for full,anchor,requested,maximum,accel,remaining in cases:
        full,anchor,requested=map(f32,(full,anchor,requested))
        # The pair planner only calls the zero-anchor specialization.
        # Nonzero anchors remain covered by the independent host oracle.
        if rest or specialized:anchor=0.0
        inverse=f32(1.0/full)
        expected=quantized_cap(anchor,requested,inverse,maximum,accel,remaining)
        c=mod.CPU(img)
        if specialized:
            # #1600 all four call sites: requested r22..25, inverse
            # r18..21, maximum r16..17, acceleration r12..15,
            # remaining r8..11. No stack argument. Check the actual
            # arithmetic result and all callee-saved registers.
            for reg,value in ((22,requested),(18,inverse)):
                c.r[reg:reg+4]=struct.pack("<f",value)
            c.r[16:18]=maximum.to_bytes(2,"little")
            c.r[12:16]=accel.to_bytes(4,"little")
            c.r[8:12]=remaining.to_bytes(4,"little")
            c.sreg=128
            saved=bytes(c.r[2:18])+bytes(c.r[28:30])
            c.run(pc)
            actual=int.from_bytes(c.r[22:26],"little")
            assert actual==expected,(img.board,"zero-anchor clone",full,requested,maximum,accel,remaining,actual,expected)
            assert saved==bytes(c.r[2:18])+bytes(c.r[28:30]) and c.r[1]==0
            assert c.sp==0x21ff and c.flag(7) and not c.edges
            start=None;masked=[]
            for cycle,_,enabled,_,_,_ in c.timeline:
                if not enabled and start is None:start=cycle
                if enabled and start is not None:
                    masked.append(cycle-start);start=None
            assert start is None
            rows.append(dict(input=[full,anchor,requested,maximum,accel,remaining],
                resultBits=actual,cycles=c.cy,stack=0x21ff-c.minsp,
                maxMaskedCycles=max(masked,default=0),specializedZeroAnchor=True,
                clipped=actual!=struct.unpack("<I",struct.pack("<f",requested))[0]))
            continue
        if rest:
            # #2040: both actual call sites on each of the four boards
            # push the 16-bit rate reference high byte then low byte.
            # The first five operands use the old zero-anchor register
            # ABI; the callee loads the reference from its stack frame.
            for reg,value in ((22,requested),(18,inverse)):
                c.r[reg:reg+4]=struct.pack("<f",value)
            c.r[16:18]=maximum.to_bytes(2,"little")
            c.r[12:16]=accel.to_bytes(4,"little")
            c.r[8:12]=remaining.to_bytes(4,"little")
            rate_addr=0x300
            cap=struct.unpack("<f",struct.pack("<I",expected))[0]
            expected_rate=min(maximum,int(f32(maximum*f32(cap*inverse))))
            c.mem[rate_addr-1:rate_addr+3]=b"\x5a"+(expected_rate^0xffff).to_bytes(2,"little")+b"\xa5"
            c.setpair(6,rate_addr)
            pushed=(7,6)
        else:
            for reg,value in ((22,anchor),(18,requested),(14,inverse)):
                c.r[reg:reg+4]=struct.pack("<f",value)
            c.r[12:14]=maximum.to_bytes(2,"little")
            c.r[8:12]=accel.to_bytes(4,"little")
            c.r[4:8]=remaining.to_bytes(4,"little")
            pushed=(7,6,5,4)
        c.sreg=128
        saved=bytes(c.r[2:18])+bytes(c.r[28:30])
        # Execute a synthetic ABI caller outside the application image;
        # every instruction of the callee and its descendants is linked
        # firmware. The wrapper only pushes the argument and removes it
        # after CALL, then returns to the interpreter's normal sentinel.
        stub=0x3ff00
        instructions={}
        addr=stub
        for reg in pushed:
            instructions[addr]=(2,"push",(f"r{reg}",),"ABI argument")
            addr+=2
        instructions[addr]=(4,"call",(hex(pc),),"exact linked callee")
        addr+=4
        returnPC=addr
        for _ in pushed:
            # Discard into caller-clobbered r0, so a callee-saved register
            # violation cannot be hidden by restoring argument registers.
            instructions[addr]=(2,"pop",("r0",),"ABI cleanup")
            addr+=2
        instructions[addr]=(2,"ret",(),"ABI caller return")
        assert not set(instructions)&set(img.code)
        img.code.update(instructions)
        try:
            c.run(stub)
        finally:
            for address in instructions:
                del img.code[address]
        actual=int.from_bytes(c.r[22:26],"little")
        assert actual==expected,(img.board,full,anchor,requested,maximum,accel,remaining,actual,expected)
        if rest:
            assert c.get(rate_addr,2)==expected_rate,(img.board,requested,actual,c.get(rate_addr,2),expected_rate)
            assert c.get(rate_addr-1)==0x5a and c.get(rate_addr+2)==0xa5
        assert saved==bytes(c.r[2:18])+bytes(c.r[28:30]) and c.r[1]==0
        assert c.sp==0x21ff and c.flag(7) and not c.edges
        # AVR-GCC may briefly mask around a multi-byte stack-pointer
        # update. Measure those actual windows, not a fictional zero.
        enter=next(i for i,x in enumerate(c.timeline) if x[1]==pc)
        leave=next(i for i,x in enumerate(c.timeline) if i>enter and x[1]==returnPC)
        timeline=c.timeline[enter:leave+1]
        caller_stack=3+len(pushed)
        assert timeline[0][4]==caller_stack+3 and timeline[-1][4]==caller_stack
        # Exclude caller sentinel and stacked arguments from callee stack;
        # retain its own return address. Exclude wrapper instructions
        # from the reported callee cycle sample.
        start=None;masked=[]
        for cycle,_,enabled,_,_,_ in timeline:
            if not enabled and start is None:start=cycle
            if enabled and start is not None:
                masked.append(cycle-start);start=None
        assert start is None
        rows.append(dict(input=[full,anchor,requested,maximum,accel,remaining],
                         resultBits=actual,cycles=timeline[-1][0]-timeline[0][0],
                         stack=max(x[4] for x in timeline)-caller_stack,
                         maxMaskedCycles=max(masked,default=0),
                         clipped=actual!=struct.unpack("<I",struct.pack("<f",requested))[0]))
        if rest:
            rows[-1].update(specializedZeroAnchor=True,resultRate=expected_rate)
    assert len(rows)==len(cases) and any(x["clipped"] for x in rows)
    return rows

def unified_energy_components(img,mod):
    """Retain linked endpoint/limit proof, replacing the retired time gain.

    This is arithmetic and ABI coverage. The complete direct/guarded
    energy trajectories and physical edge/compare timing are still required
    from the actual Timer1 replays; no motion timing claim is made here.
    """
    from linked_period_hint import unified_period_details
    retired=('MotionPlanner::prepareStepProfile(', 'StepExecutor::nextStepSpeed(',
             'RampArithmetic::gain(')
    assert not any(n.startswith(retired) for n in img.symbols)
    quantizer=img.symbols['MotionNumericDomain::quantizedProfileRate(float, float, unsigned int)']
    # The former cross-product also varied ramp lengths and acceleration;
    # those do not affect the endpoint quantizer. Retain every distinct
    # old endpoint input, including asymmetric and invalid finite probes.
    endpoints=[]
    for full,start,end in ((32.,4.,12.),(32.,12.,4.),(.3,.3,.3),
            (1.,0.,1.),(1.,1.5,-1.),(1.,float('nan'),float('inf')),
            (1.,.00001,.99999),(.125,.125,.0625)):
        full,start,end=map(f32,(full,start,end));inverse=f32(1.0/full)
        for maximum in (10,15238,31250,65535):
            for value in (start,end):
                scaled=f32(maximum*f32(value*inverse))
                expected=0 if not math.isfinite(scaled) or scaled<=0 else min(maximum,int(scaled))
                c=mod.CPU(img);c.sreg=128
                c.r[22:26]=struct.pack('<f',value)
                c.r[18:22]=struct.pack('<f',inverse);c.setpair(16,maximum)
                saved=bytes(c.r[2:18])+bytes(c.r[28:30])
                c.run(quantizer)
                assert c.pair(24)==expected,(img.board,value,inverse,maximum,c.pair(24),expected)
                assert saved==bytes(c.r[2:18])+bytes(c.r[28:30]) and c.r[1]==0
                assert c.sp==0x21ff and c.flag(7) and not c.edges
                endpoints.append(dict(input=[str(full),str(value),maximum],rate=expected,
                    cycles=c.cy,stack=0x21ff-c.minsp))
    assert len(endpoints)==64
    caps=linked_caps(img,mod)
    period=unified_period_details(img)
    print(img.board,len(endpoints),'linked endpoint cases;',len(caps),'quantized caps;',
          sum(g['cases'] for g in period['groups'].values()),'actual shared period/ABI cases PASS',flush=True)
    return dict(legacyRampRemoved=True,physicalMotionProofRequired=True,quantizedEndpoints=endpoints,
                quantizedCaps=caps,sharedPeriod=period)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--evidence",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    spec=importlib.util.spec_from_file_location("energy",Path(__file__).with_name("current-direct-energy-linked.py"))
    el=importlib.util.module_from_spec(spec);spec.loader.exec_module(el)
    el.COMPACT=el.FAST_PROFILE=True
    mod=el.load_interpreter(args.evidence)
    result={"scope":__doc__,"boards":{}}
    with tempfile.TemporaryDirectory() as tmp:
        archive=Path(tmp)/"firmware.zip"
        result["candidate_sha"],result["metadata"]=el.sl.evidence(args.evidence,archive)
        for board in el.sl.lt.BOARDS:
            img=mod.Image(archive,board)
            assert img.sizes["StepExecutor::stepClocks"]==22
            if "GuardedRamp" not in result["metadata"][board]["layout"]:
                assert img.sizes["PrintLine::direct"]==pl.SLOT_SIZE
                result["boards"][board]=unified_energy_components(img,mod)
                args.out.write_text(json.dumps(result,indent=2)+"\n")
                continue
            # Retained historical guarded-ramp reference, not the current executor.
            assert img.sizes["PrintLine::direct"]==69
            planner=img.find("MotionPlanner::prepareStepProfile(PrintLine&)")
            quantizer=img.symbols["MotionNumericDomain::quantizedProfileRate(float, float, unsigned int)"]
            rows=[]
            for full,start,end in ((32.,4.,12.),(32.,12.,4.),(.3,.3,.3),
                (1.,0.,1.),(1.,1.5,-1.),(1.,float("nan"),float("inf")),
                (1.,.00001,.99999),(.125,.125,.0625)):
                full,start,end=map(f32,(full,start,end))
                for maximum,accel,remaining in itertools.product((10,15238,31250,65535),
                    (61,40000,228570,1023999000),(1,32,161,2147483647)):
                    expected,feasible=prepared(full,start,end,maximum,accel,remaining)
                    c=mod.CPU(img);addr=img.addr("PrintLine::direct")
                    c.mem[addr:addr+69]=bytes(69)
                    c.put(addr+2,0);c.put(addr+3,17)
                    # Drive the linked producer and consumer separately so asymmetric and
                    # invalid synthetic endpoint inputs keep their independent oracle.
                    c.sreg=128
                    for off,value in ((58,start),(60,end)):
                        c.r[22:26]=struct.pack("<f",value)
                        c.r[18:22]=struct.pack("<f",f32(1.0/full))
                        c.setpair(16,maximum);c.run(quantizer)
                        c.put(addr+off,c.pair(24),2)
                    quantization_cycles=c.cy
                    c.put(addr+48,accel,4)
                    c.put(addr+56,maximum,2);c.put(addr+64,remaining,4)
                    c.setpair(24,addr);c.run(planner)
                    actual=(c.get(addr+58,2),c.get(addr+60,2),c.get(addr+24,4),c.get(addr+28,4))
                    assert actual==expected,(board,full,start,end,maximum,accel,remaining,actual,expected)
                    assert actual[2]+actual[3]<=remaining and c.get(addr)&1
                    assert c.flag(7) and not c.edges and c.sp==0x21ff
                    assert not any(not i for _,_,i,_,_,_ in c.timeline)
                    rows.append(dict(input=[str(full),str(start),str(end),maximum,accel,remaining],
                        profile=actual,energyReachable=feasible,cycles=c.cy-quantization_cycles,
                        twoEndpointQuantizationCycles=quantization_cycles,stack=0x21ff-c.minsp))
            # The elapsed-time integrator is now exclusively guarded
            # direct motion. Exercise actual Timer1 publication on a
            # homed Z distance guard, not a removed queue owner/pack.
            # Twenty-slot time products remain arithmetic-only probes.
            ramp=[]
            for acceleration,epoch,low,braking in itertools.product(
                (0,1,3,4,65535,65536,228570,0xffffff),(0,1,3,4),
                (0,0xffffff00,0xffffffff),(False,True)):
                c,pc,addr,errors,o=mod.setup(img,owner=0,delta=(0,0,100,0),
                    rate=10,n=1,phase="decel" if braking else "accel",
                    advance=False,ratio=0,zcor=0,remaining=100)
                assert o == -34
                c.symput("motorWake",31,1,4);c.symput("motorWake",31,1,5)
                c.symput("Printer::zMotion",100,4,24) # direct target
                c.put(addr+1,c.get(addr+1)|96) # GuardedStop::Distance
                for off,val,size in ((24,0 if braking else 100,4),(28,100 if braking else 0,4),
                    (52,acceleration,4),(56,31250,2),(58,10,2),(60,10,2)):
                    c.put(addr+off,val,size)
                c.symput("StepExecutor::stepClocks",low,4,0)
                c.symput("StepExecutor::stepClocks",0,4,4)
                c.symput("StepExecutor::stepClocks",31250 if braking else 10,2,8)
                c.symput("StepExecutor::stepClocks",epoch,1,10)
                c.symput("StepExecutor::guardedIntervalTicks",1600000,4)
                c.symput("StepExecutor::queuedRate",1234,2)
                c.symput("StepExecutor::stepIntervalTicks",765432,4)
                clock=img.addr("StepExecutor::stepClocks")+11
                queue_clock=bytes(c.mem[clock:clock+11])
                c.mem[0x6f]=2;c.cy=5;c.timer_live=True;c.sreg=0
                c.run(17*4)
                elapsed=(epoch<<32)+low+1600000
                gain=(elapsed>>8)*acceleration>>10
                expected=max(10,31250-gain) if braking else min(31250,10+gain)
                width=32 if expected<8192 else 4096
                base=expected//width*width
                period=16000000//expected if expected<512 else (
                    16000000//base-(16000000//base-16000000//(base+width))*(expected%width)//width)
                assert c.symget("StepExecutor::guardedIntervalTicks",4)==max(512,period),(
                    board,acceleration,epoch,low,braking,expected)
                assert c.symget("StepExecutor::stepClocks",4,0)==elapsed&0xffffffff
                assert c.symget("StepExecutor::stepClocks",1,10)==min(4,elapsed>>32)
                assert c.symget("StepExecutor::stepClocks",4,4)==1
                assert c.get(addr+64,4,signed=True)==99
                assert [v for pin,v,t in c.edges if pin=="Z"]==[1,0]
                assert c.symget("StepExecutor::queuedRate",2)==1234
                assert c.symget("StepExecutor::stepIntervalTicks",4)==765432
                assert bytes(c.mem[clock:clock+11])==queue_clock
                assert not any("di3" in name for name,_ in c.calls),c.calls
                ramp.append(dict(acceleration=acceleration,epoch=epoch,low=low,braking=braking,n=1,
                    rate=expected,cycles=c.cy,stack=0x21ff-c.minsp,
                    nextTop=c.get(0x88,2),calls=[name for name,_ in c.calls]))
            # Directly invoke the unique linked leaf only with its actual
            # ABI; no recompilation or host replacement of the AVR body.
            gain_pc=img.find("RampArithmetic::gain(")
            gain_rows=[]
            rng=random.Random(3201546)
            values=(0,1,2,3,4,255,256,1023,1024,65535,65536,0xffffff,0x1000000,0x80000000,0xffffffff)
            cases=list(itertools.product(values,values,range(5)))
            cases += [(rng.getrandbits(32)>>rng.randrange(32),rng.getrandbits(32)>>rng.randrange(32),rng.randrange(5)) for _ in range(1024)]
            for low,a,epoch in cases:
                c=mod.CPU(img)
                c.r[22:26]=low.to_bytes(4,"little")
                c.r[18:22]=a.to_bytes(4,"little")
                c.r[16]=epoch;c.sreg=128
                saved=bytes(c.r[2:18])+bytes(c.r[28:30])
                c.run(gain_pc)
                expected=min(65535,((((epoch<<32)|low)>>8)*a)>>10)
                assert int.from_bytes(c.r[24:26],"little")==expected,(board,low,a,epoch,expected)
                assert saved==bytes(c.r[2:18])+bytes(c.r[28:30]) and c.r[1]==0
                assert c.flag(7) and not c.edges and not any("di3" in name for name,_ in c.calls)
                gain_rows.append(dict(low=low,acceleration=a,epoch=epoch,gain=expected,cycles=c.cy,stack=0x21ff-c.minsp))
            caps=linked_caps(img,mod)
            result["boards"][board]=dict(planner=rows,ramp=ramp,gain=gain_rows,quantizedCaps=caps)
            print(board,len(caps),"exact linked quantized caps;",sum(x["clipped"] for x in caps),"clipped;",max(x["cycles"] for x in caps),"max sampled cycles",flush=True)
            print(board,len(rows),"exact linked preparations;",sum(not x["energyReachable"] for x in rows),
                "infeasible endpoint probes;",len(ramp),"linked ramp publications;",len(gain_rows),"gain calls;",
                "gain cycles",min(x["cycles"] for x in gain_rows),max(x["cycles"] for x in gain_rows),
                "max gain stack",max(x["stack"] for x in gain_rows),flush=True)
            args.out.write_text(json.dumps(result,indent=2)+"\n")
if __name__=="__main__":
    main()
