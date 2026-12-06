#!/usr/bin/env python3
"""Independent timer-edge oracle for the linked E-clock replay adapters.

The oracle advances an 8-bit register and latches equality from the OLD
counter on each timer edge, as DS40002211A figure 16-10 specifies. It
does not reuse the adapter's absolute-cycle formula to locate the flag.
"""
import importlib.util
from pathlib import Path
import sys

sys.dont_write_bytecode=True

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'tools/task0032'))
from timer0_compare import compare_times
from advance_service import service_lower_bound

spec=importlib.util.spec_from_file_location('e_service',root/'tools/task0032/e-service-admission.py')
admission=importlib.util.module_from_spec(spec);spec.loader.exec_module(admission)

cases=0
for start in range(256):
    counter=start
    equality={};flag={}
    for edge in range(1,257):
        old=counter
        counter=(counter+1)&255
        equality.setdefault(counter,edge)
        flag.setdefault(old,edge)
    for offset in range(2,256):
        target=(start+offset)&255
        for phase in range(64):
            sample=start*64+phase
            expected_equality=start*64+equality[target]*64
            expected_flag=start*64+flag[target]*64
            got=compare_times(sample,offset)
            assert got==(expected_equality,expected_flag),(start,offset,phase,got)
            # The shortest legal W1C guard is still before equality,
            # not just before the newly corrected, later interrupt flag.
            assert sample+64<got[0]<got[1]
            cases+=1

# Absolute clock epochs must survive counter wraps and host 32-bit seams.
for epoch in (16384,1<<32,1<<48):
    for sample in (0,1,63,64,127,255*64+63):
        for offset in (2,37,41,254,255):
            assert compare_times(epoch+sample,offset)==tuple(epoch+t for t in compare_times(sample,offset))

# PWM increments the old OCR by 64. Starting at the current equality,
# independently advance the register: current OCF appears after one
# edge, whereas the next target is reached after 64 edges. A write
# after flag visibility must therefore finish strictly before 4032.
for old_ocr in range(256):
    counter=old_ocr;visible=None;next_equality=None
    for edge in range(1,65):
        old=counter;counter=(counter+1)&255
        if old==old_ocr:visible=edge*64
        if counter==(old_ocr+64)&255:next_equality=edge*64
    assert visible==64 and next_equality==4096
    assert next_equality-visible==4032
    for pending_work in (0,3930,4030,4031,4032,4095,4096,100000):
        assert (64+pending_work<=4095)==(pending_work<=4031)

# Standalone service/supply bounds must include the hardware delay even
# without the optional joint-window visibility allowance. Phase zero is
# a realizable upper-wait witness; composition also covers long chunks.
for interval in (1,2,36,40,254,255,256,508,509,100000,0xffffffff):
    remaining=interval;wait=0;chunks=0
    while remaining and chunks<3:
        chunk=min(254,remaining)
        _,event=compare_times(0,chunk+1)
        wait+=event;remaining-=chunk;chunks+=1
    # Summarize repeated maximum chunks independently of their count in
    # either bound implementation; no huge full-width event loop.
    full,tail=divmod(remaining,254)
    wait+=full*compare_times(0,255)[1]
    chunks+=full
    if tail:
        wait+=compare_times(0,tail+1)[1];chunks+=1
    own=250
    row=service_lower_bound(160000,interval,own,0,0,False)
    assert row['normalWaitUpperCycles']==wait
    assert row['pulseBlockUpperCycles']==wait+chunks*own
    assert admission.burst_complete_upper(1,interval,own,0,False,
                                          initial_reset_possible=False)==wait+chunks*own
    # A masked reset may restart the longer DIR wait. The near old OCR
    # contributes a separate natural wake and selection before either wait.
    direction_wait=compare_times(0,41)[1]
    normal=wait+chunks*own
    cold=max(normal,direction_wait+own)+128+own
    assert admission.burst_complete_upper(1,interval,own,0,False)==cold
    assert admission.burst_complete_upper(2,interval,own,0,False)==cold+normal
    assert row['directionWaitUpperCycles']==direction_wait==2688

print(f'Timer0: {cases} counter/offset/prescaler cases, wrap epochs and independent service-wait witnesses PASS')
