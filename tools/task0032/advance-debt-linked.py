#!/usr/bin/env python3
"""Actual linked Timer1 admission and Timer0 Advance service at debt limits.

Serial vector entries on the same AVR image/state; not concurrent IRQ timing.
Carry-in states deliberately exercise the entire signed admission envelope.
No fabricated service credits, no step debt mutation by the test after setup.
"""
import argparse
import importlib.util
import itertools
import json
import math
from pathlib import Path
import tempfile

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

def fixture(mod,el,img,negative,q,lead,reverse):
    c,pc,move,errors,o=mod.setup(img,owner=1,delta=(100,61,0,100),
        rate=10000,n=1,phase="cruise",advance=True,ratio=1,zcor=0,
        negative=negative,remaining=100)
    assert o == -10 and img.sizes["PrintLine::queue"]==2237
    assert img.sizes[OUTPUT] in (10,17)
    sign=-1 if negative else 1
    c.symput("motorWake",31,1,4);c.symput("motorWake",31,1,5)
    c.put(move+86,16384,2)
    c.symput(OUTPUT,q+lead,2,0);c.symput(OUTPUT,lead,2,2)
    c.symput(OUTPUT,-sign if reverse else sign,1,13 if img.sizes[OUTPUT]==17 else 6)
    if img.sizes[OUTPUT]==17:c.symput(OUTPUT,0,4,9) # already due carry-in
    c.mem[0x6e]=7
    accel=228570;drop=2*accel;maximum=10000
    clock=img.addr("StepExecutor::stepClocks")+11
    c.put(move+64,accel,4)
    c.put(clock,1000000,4);c.put(clock+4,(maximum**2+drop-1)//drop,4)
    c.put(clock+8,1000,2);c.put(clock+10,0)
    c.symput("StepExecutor::queuedRate",1000,2)
    c.symput("StepExecutor::queuedCadenceScale",65535,2)
    c.symput("Printer::digitCompensation",0,2,22)
    c.symput("stepperWait",0,4)
    c.setpair(24,move);c.sreg=128
    c.run(img.symbols["StepExecutor::armQueuedEnergy(PrintLine&)"])
    assert c.get(clock,4)==1000000+drop and c.get(clock+8,2)==math.isqrt(1000000+drop)
    assert debt(c)==q and c.symget(OUTPUT,2,2,signed=True)==lead
    assert not c.edges and c.sp==0x21ff
    c.put(0x88,3000,2)
    return c,move,errors,o

def trial(mod,el,img,negative,lead,reverse,prefix,resume):
    sign=-1 if negative else 1
    # Carry-in debt permits either two complete individual slots or none.
    # A third compare must reject the entire E+ECMP+XYZ transaction.
    initial_q=((-32763 if prefix else -32766) if negative else
               (16380 if prefix else 16383))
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
        assert debt(c)==initial_q+2*sign*(done+1)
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
    assert q==initial_q+2*sign*done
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
    assert debt(c)==q+2*sign
    assert not any(p.startswith("E") for p,s,t in c.edges)
    assert sum(p=="X" and s for p,s,t in c.edges)==1
    return dict(negative=negative,lead=lead,reverse=reverse,prefix=prefix,resume=resume,
                initial_q=initial_q,prefix_slots=done,services=services,retry_slots=delivered,
                initial_cycles=initial_cycles,service_cycles=service_cycles,retry_cycles=retry_cycles)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--evidence",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    spec=importlib.util.spec_from_file_location("energy",Path(__file__).with_name("current-direct-energy-linked.py"))
    el=importlib.util.module_from_spec(spec);spec.loader.exec_module(el)
    el.FAST_PROFILE=el.COMPACT=el.QUEUE_ENERGY=True
    # checked_layout validates the complete current physical owner layout.
    el.sl.LAYOUT["ExtrusionOutput"]=(10,{"pendingSteps_":0,"leadSteps_":2,
        "relaxTicks_":4,"stepInterval_":5,"direction_":6,"draining_":7,
        "advanceEnabled_":8,"inhibitMask_":9})
    mod=el.load_interpreter(a.evidence)
    result={"scope":__doc__,"boards":{},"releaseProof":False}
    with tempfile.TemporaryDirectory() as d:
        archive=Path(d)/"firmware.zip"
        result["candidate_sha"],result["metadata"]=el.sl.evidence(a.evidence,archive)
        for board in el.sl.lt.BOARDS:
            img=mod.Image(archive,board)
            rows=[trial(mod,el,img,*args) for args in itertools.product(
                (False,True),(0,2500,16383),(False,True),(False,True),(False,True))]
            result["boards"][board]=rows
            print(board,len(rows),"linked debt boundary/retry cases",flush=True)
            a.out.write_text(json.dumps(result,indent=2)+"\n")

if __name__=="__main__":main()
