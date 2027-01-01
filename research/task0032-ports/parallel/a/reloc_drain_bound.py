"""Combine the conditional M400 bounds, including revocation before DIR.
Arguments: firmware checkout, objdump, 3006 1442 3007 1443,
V1 pilot and native directories, V2 clock directory.
"""
from argparse import Namespace
from hashlib import sha256
from itertools import product,pairwise
import json
from pathlib import Path
import runpy
import sys
from zipfile import ZipFile

import reloc_idle_z as idle
import reloc_drain_progress as pump

G=pump.G
GAP=42661
ALIGN=GAP+idle.h.H
DEBT=GAP+65535
Z=51017+ALIGN
FIRST=18530
FOL=6922


def service(fw,archive):
    tool=fw/'tools/task0032/advance_service.py'
    assert sha256(tool.read_bytes()).hexdigest()=='d4abc50f7bc01019a879058ab3dd2d260e0a3faa27882d62f567ded1a2e0de0f'
    upper=runpy.run_path(str(tool))['pending_admission_upper']
    with ZipFile(archive) as z:
        def board(name):return json.loads(z.read(name+'.json'))['boards'][idle.h.BOARD]
        irq=board('task0032/irq-cpu');report=board('a73-linked')
        fg=report['foregroundMask']
        extra=fg['eepromAdmission']
        assert extra==report['checkedLeaseResponse']['eeprom']
        assert (extra['maxInFlightInstructionCycles'],extra['continuousForegroundHeaterResponseCycles'])==(6,1000)
        base=upper(irq,fg)['pendingToSelectionUpperCycles']
        selection=upper(irq,{**fg,**extra})['pendingToSelectionUpperCycles']
        drain,=[r for r in fg['rows'] if r['function'].startswith('ExtrusionOutput::drain(')]
        assert not drain['unclosedMaskedCalls'] and len(drain['maskedCalls'])==2
        assert 'setLeadSteps' in drain['maskedCalls'][0]['function']
        assert 'startTimer' in drain['maskedCalls'][1]['function']
        activation=drain['fullyMaskedAcyclicCalleeCycles']
        latency=selection+irq['21']['ownCpuBodyCycles']+10+9
        assert (base,selection,latency,activation)==(3960,3963,4234,323)
        assert 42*64+latency==FOL and activation+128+latency+2*FOL+1==FIRST
    executor=(fw/'Repetier/StepExecutor.cpp').read_text()
    assert 'queuedExitEnergy=0;\n    updateAdvanceSteps(move,0);\n    finishMove(move,true);\n    return 1000;' in executor
    assert 'const uint32_t lead = uint32_t(speed) * uint16_t(move.stepProfile.advanceL);' in executor
    src=(fw/'Repetier/ExtrusionOutput.h').read_text()
    assert 'if (uint16_t(q) && steps<leadSteps_ && pendingSteps_<=0) ++steps;' in src
    order=['bool drain() {','setLeadSteps(0);','const int16_t pending = pendingSteps_;',
           'draining_ = pending != 0;', 'if (pending)','armTimer(pending);','return pending == 0;']
    for token in order:src=src.split(token,1)[1]
    assert 'if (!(mask & _BV(EXTRUDER_OCIE)))' in src
    assert 'return !advanceEnabled_ || pending >= 2 || pending <= -2 || draining_;' in src
    print('COMPA ordinary/EEPROM',base,selection,'activation/first/next',activation,FIRST,FOL)


def max_after_release(p,h):
    assert -32767<=p<=32767 and 0<=h<=16383 and -32767<=p-h<=16384
    return max(abs(p-h),h)


def ceiling(stages,nz,ne):
    assert 1<=stages<=4 and nz>=0 and 0<=ne<=32767
    return stages*(ALIGN+DEBT+2*G+FIRST)+(nz+stages-1)*Z+ne*FOL


def checks():
    assert (ALIGN,DEBT,Z,G)==(85161,108196,136178,6400512)
    assert GAP==max(3001,idle.h.H+160+1)
    # After an arbitrary prefix, any one effective lead release may
    # occur. Count only pulses still serviceable at/after first drain.
    trials=0
    for p,h in product([*range(-31,32),-32767,-32766,-16384,16384,32766,32767],
                       [*range(33),16382,16383]):
        if not -32767<=p-h<=16384:continue
        bound=max_after_release(p,h)
        assert bound<=32767
        for n in range(abs(p)+1):
            q=p-n*((p>0)-(p<0))-h
            assert abs(q)<=bound and n+abs(q)<=abs(p)+h
            trials+=1
    print('prefixes',trials,'max after release',max_after_release(-16384,16383))
    # Enumerate short paths with any number of steps before each cut,
    # including no step. A cut while waiting for the next Z step still
    # costs up to a full period. Final section drains completely.
    cases=0
    def visit(a,targets,k,count,used):
        nonlocal cases
        gap=targets[k]-a
        direction=(gap>0)-(gap<0)
        if k+1==len(targets):
            total=count+abs(gap)
            cost=used+abs(gap)*Z
            assert total<=variation and cost<=(variation+k)*Z
            cases+=1
            return
        for done in range(abs(gap)+1):
            charge=done+int(done<abs(gap))
            visit(a+done*direction,targets,k+1,count+done,used+charge*Z)
    for k in range(1,5):
        for seq in product(range(-2,3),repeat=k+1):
            variation=sum(abs(a-b) for a,b in pairwise(seq))
            visit(seq[0],seq[1:],0,0,0)
    print('target paths',cases)
    # A canceled service may spend the entire initial wait with no
    # pulse. Recheck each possible split across four drain epochs.
    cases=0
    for k in range(1,5):
        for counts in product(range(8),repeat=k):
            n=sum(counts)
            cost=sum(FIRST+m*FOL for m in counts[:-1])
            cost+=FIRST+(counts[-1]-1)*FOL if counts[-1] else 0
            assert cost<=k*FIRST+n*FOL
            cases+=1
    print('drain partitions',cases)
    # Undercharges detected by zero-net reversals and revocation.
    assert abs(-7-(-8))+abs(-8-(-7))==2>abs(-7-(-7))
    assert max_after_release(1,1)>abs(1-1)
    assert FIRST+FIRST>FIRST+FOL
    # Three cuts can each delay until just before DIR/first pulse.
    # Omitting the restart term is unsafe even for a single pulse.
    series=3*(FIRST-1)+FIRST
    assert series>FIRST+FOL and series<=4*FIRST+FOL
    print('coefficient per stage',ceiling(1,0,0))
    for k,nz,ne in [(1,0,1),(2,1,1),(3,2,1),(4,2,1),(4,392,71)]:
        print('illustration',k,nz,ne,'cycles',ceiling(k,nz,ne))


def run(fw,dump,oa,on,fa,fn,pa,pn,clock):
    pump.run(fw,dump,oa,on,fa,fn)
    idle.run(Namespace(arduino=fa,native_zip=fn,pilot=pa,native=pn,clock=clock))
    service(fw,fa)
    checks()
    print('conditional only releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=10:raise SystemExit(__doc__)
    run(*map(Path,sys.argv[1:]))
