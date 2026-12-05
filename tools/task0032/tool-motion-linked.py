#!/usr/bin/env python3
"""Linked AVR regressions for tool initialization, Direct starts, pressure-only wake and Z withdrawal.

Declared admitted warm configuration and selected tool; real compiled Apply,
prepareDirectMove and armDirectStep instructions. No boot/EEPROM/UI admission,
interrupt chronology, physical E delivery, mechanical or release claim.
The stop check is cancellation after real startup and before the first
logical step, not moving deceleration or a wall-time stop-latency certificate.
The Z withdrawal check observes the four 5 mm arguments at Calibration::moveZ entry.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import sys
import subprocess
import time
import tempfile
import zipfile

sys.dont_write_bytecode = True
BOARDS = ('RF1000', 'RF2000', 'RF2000v2', 'RF2000-X44')
CACHE = 'Extruder::motionJerk_'
LAYOUT = {
    'PrintLine': (93, {'joinFlags':0, 'flags':1, 'primaryAxis':2, 'dir':3,
        'delta':4, 'fullSpeed':20, 'stepProfile':68, 'stepsRemaining':88, 'task':92}),
    'StepProfile': (20, {'accelSteps':0, 'decelSteps':4, 'fAcceleration':8,
        'vMax':12, 'vStart':14, 'vEnd':16, 'advanceL':18}),
    'StepClock': (11, {'ticks':0, 'steps':4, 'peak':8, 'epochs':10}),
    'Extruder': (100, {'stepsPerMM':9, 'maxFeedrate':13, 'maxAcceleration':17,
        'maxEJerk':21, 'advanceL':25}),
    'DirectPosition': (8, {'steps_':0, 'target_':4}),
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def fget(c, address):
    return struct.unpack('<f', bytes(c.mem[address:address+4]))[0]


def fput(c, address, value):
    c.mem[address:address+4] = struct.pack('<f', value)


def selected(c):
    return c.symget('Extruder::current', 2)


def effective(c):
    return fget(c, c.img.addr(CACHE))


def tool_state(c, tool):
    ptr = c.img.addr('extruder') + LAYOUT['Extruder'][0]*tool
    return {name:fget(c, ptr+off) for name, off in
            (('steps',9), ('feed',13), ('acceleration',17), ('jerk',21), ('advance',25))}


def configure(c, tool, steps, feed, acceleration, jerk):
    ptr = c.img.addr('extruder') + LAYOUT['Extruder'][0]*tool
    for off, value in ((9,steps), (13,feed), (17,acceleration), (21,jerk), (25,0.)):
        fput(c, ptr+off, value)


def profile(c, direct):
    return {name:c.get(direct+off, 2) for name, off in
            (('vMax',80), ('vStart',82), ('vEnd',84))}


def result32(c):
    return int.from_bytes(bytes(c.r[22:26]), 'little')


def symbol(img, prefix):
    matches = [name for name in img.symbols if name.startswith(prefix)]
    assert len(matches) == 1, (prefix, matches)
    return matches[0]


def timer1(c,snap):
    # Existing isolated-vector interpreter contract, not concurrent wall time.
    c.cy=5;c.timeline=[];c.calls=[];c.timer_writes=[]
    c.timer_live=True;c.timer0_reads=0;c.timer0_flag_cleared_at_wrap=0
    c.mem[0x6f]=2;c.mem[0x36]=0
    result=snap.run_call(c,'__vector_17')
    result['ocr1a']=c.get(0x88,2)
    result['remainingWait']=c.symget('stepperWait',4)
    return result


def fresh(mod, img, snap, prepare_chain):
    c, base, _ = prepare_chain(mod, img, ((144,144,1,1310),)*3,
                               5000, 1000, 0, True, 40 if img.board=='RF2000v2' else 36)
    init = snap.initialize_planner(c, mod)
    # Explicit fixture prehistory is discarded before this isolated component.
    # No prepared-prefix instructions or physical steps are executed.
    c.mem[base:base+2237] = bytes(2237)
    assert c.symget('Printer::extrusionOutput',2) == 0
    assert c.symget('Printer::extrusionOutput',2,2) == 0
    return c, init


def pressure_only_wake(mod, img, snap, prepare_chain, tool):
    c, _ = fresh(mod, img, snap, prepare_chain)
    move = img.addr('PrintLine::queue')
    output = 'Printer::extrusionOutput'
    clock = '(anonymous namespace)::elapsedMs'
    assert img.sizes['motorWake'] == 6 and img.sizes[output] == 17
    c.symput('Extruder::current', img.addr('extruder') + LAYOUT['Extruder'][0] * tool, 2)
    assert c.get(selected(c)) == tool
    c.put(move + 3, 0x11)  # a positive X move with zero base E
    c.symput('motorWake', 1, 1, 4)
    c.symput('motorWake', 1, 1, 5)
    c.symput(output, 4 | 8, 1, 16)  # disabled driver and independent pressure inhibit
    c.symput(clock, 0, 4)

    def enable():
        c.setpair(24, move)
        snap.run_call(c, 'StepExecutor::enableSteppers(PrintLine&)')
        return c.r[24]

    assert enable() == 1  # genuine travel needs only X
    assert c.symget(output, 1, 16) == 12 and c.symget('motorWake', 1, 4) == 1
    c.put(move + 86, 143, 2)
    assert enable() == 0
    active = 1 | (8 << tool)
    assert c.symget('motorWake', 1, 4) == active and c.symget('motorWake', 1, 5) == 1
    c.symput(clock, 26, 4)
    assert enable() == 0 and c.symget(output, 1, 16) == 12
    c.symput(clock, 27, 4)
    assert enable() == 1 and c.symget('motorWake', 1, 5) == active
    assert c.symget(output, 1, 16) == 8 and c.symget(output, 2) == 0
    return dict(board=img.board, tool=tool, settledAtMs=27, readyMask=active,
                remainingInhibit=c.symget(output, 1, 16))


def run_direct(mod, img, snap, prepare_chain, tool, feed, jerk):
    c, warm = fresh(mod, img, snap, prepare_chain)
    count = img.sizes['extruder']//LAYOUT['Extruder'][0]
    assert count in (1,2) and 0 <= tool < count
    c.symput('Extruder::current', img.addr('extruder')+LAYOUT['Extruder'][0]*tool, 2)
    configure(c, tool, 2., feed, 10000., jerk)
    before = [tool_state(c, t) for t in range(count)]
    init = snap.run_call(c, 'Extruder::applyCurrentSettings()')
    after = [tool_state(c, t) for t in range(count)]
    assert all(before[t] == after[t] for t in range(count) if t != tool)
    expected_jerk = struct.unpack('<f',struct.pack('<f',jerk))[0]
    assert after[tool] == before[tool], (before,after)
    assert effective(c) > 140.
    tx = snap.tx_state(c)
    repeated = snap.run_call(c, 'Extruder::applyCurrentSettings()')
    assert snap.tx_state(c) == tx, 'idempotent Apply unexpectedly published TX'
    assert effective(c) > 140.
    assert fget(c, selected(c)+21) == expected_jerk

    direct = img.addr('PrintLine::direct')
    c.mem[direct:direct+93] = bytes(93)
    c.put(direct+92, 2)  # admitted ordinary direct reservation, declared prehistory
    assert img.sizes['Printer::extruderDirect']==8
    c.symput('Printer::extruderDirect',0,4)
    c.symput('Printer::extruderDirect',8,4,4)  # same admitted requested displacement
    steps = 0x2000
    assert img.addr('__bss_end') < steps
    c.mem[steps:steps+16] = struct.pack('<iiii',0,0,0,8)
    c.setpair(24,steps)
    c.r[22]=1  # stoppable
    c.r[20]=0  # configured feed
    for r in range(14,20):
        c.r[r]=0  # explicitFeedrate unused, GuardedStop::Normal
    prep = snap.run_call(c, symbol(img, 'PrintLine::prepareDirectMove('))
    assert c.get(direct+92)==5 and c.get(direct+40)==1 and c.get(direct+88,4)==8
    generated = profile(c,direct)
    assert generated == dict(vMax=1,vStart=1,vEnd=1), generated

    # Real startup owns the energy and Bresenham clock initialization.
    # The fixture already declares the existing motor channels settled.
    start = timer1(c,snap)
    assert c.get(direct+92)==7
    assert start['remainingWait']+start['ocr1a']==16000000, start
    clock = img.addr('StepExecutor::stepClocks')
    assert c.get(clock,4)==1 and c.get(clock+4,4)==0 and c.get(clock+8,2)==1
    # Separately re-enter the actual arming component from its own valid
    # generated clock. It remains at the same plateau energy before a step.
    c.setpair(24,direct)
    arm = snap.run_call(c,symbol(img,'StepExecutor::armDirectStep('))
    first=result32(c)
    assert first==16000000 and c.get(clock,4)==1 and c.get(clock+4,4)==0
    assert c.symget('Printer::extruderDirect',4)==0
    assert c.symget('Printer::extruderDirect',4,4)==8
    assert not c.edges
    # Exercise cancellation at the generated first arm in every selected case.
    request = snap.run_call(c,'PrintLine::stopDirectMove()')
    assert c.get(direct+92)==9
    serial_vectors=[]
    for _ in range(600):
        serial_vectors.append(timer1(c,snap))
        if c.get(direct+92)==0:
            break
    else:
        raise AssertionError('first-slot stop did not retire in 600 isolated Timer1 calls')
    assert c.get(direct+92)==0 and c.get(direct+88,4)==0
    assert c.get(clock+4,4)==0 and not c.edges
    assert c.symget('Printer::extrusionOutput',2)==0
    assert c.symget('Printer::extruderDirect',4)==0
    assert c.symget('Printer::extruderDirect',4,4)==0
    stop_report = dict(request=request,serviceVectors=len(serial_vectors),
        firstService=serial_vectors[0],lastService=serial_vectors[-1],
        maximumVectorCycles=max(v['cycles'] for v in serial_vectors),
        finalPhase=0,logicalSteps=0,physicalEdges=0,initialDirectTarget=8,finalDirectTarget=0,
        scope='Real stop after actual initial arming; actual Timer1 service-only wait countdown then retirement before first logical step, serial vectors; no moving-stop or wall-time latency claim')
    return dict(board=img.board,selectedTool=tool,feed=feed,configuredJerk=jerk,
        before=before,after=after,effectiveJerk=effective(c),profile=generated,
        firstArmedDelay=first,physicalAxisFeed=snap.fget(c,'Printer::maxFeedrate_',3),
        physicalInterval=c.symget('Printer::extrusionOutput',4,5),
        initializer=init,idempotentInitializer=repeated,initializationTx=tx,
        prepare=prep,startup=start,arm=arm,stopBeforeFirstStep=stop_report,
        selectedToolIsDeclaredPrehistory=True,otherToolsUnchanged=True,
        warmInitializer=warm,releaseProof=False)


def run_reset(mod,img,snap,prepare_chain):
    c,_ = fresh(mod,img,snap,prepare_chain)
    configure(c,0,2.,1.,10000.,1.)
    first=snap.run_call(c,'Extruder::applyCurrentSettings()')
    high=effective(c)
    assert high>140.
    # Both calibrations are already in the accepted numerical domain.
    # Preserve the configured/live jerk reached by the first Apply, changing
    # only S and a, to reveal the legacy historical ratchet separately.
    fput(c,selected(c)+9,280.)
    fput(c,selected(c)+17,31.)
    tx=snap.tx_state(c)
    second=snap.run_call(c,'Extruder::applyCurrentSettings()')
    low=effective(c)
    third=snap.run_call(c,'Extruder::applyCurrentSettings()')
    assert snap.tx_state(c)==tx and effective(c)==low
    assert low==1., (high,low)
    assert not c.edges
    return dict(board=img.board,firstEffective=high,afterResolutionAccelerationChange=low,
        configuredJerk=fget(c,selected(c)+21),legacyRatchetRemoved=True,
        initial=first,transition=second,idempotent=third,releaseProof=False)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--evidence',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    root=Path(__file__).resolve().parents[2]
    evidence=a.evidence.resolve()
    a.out.unlink(missing_ok=True)
    started=time.perf_counter()
    sys.path.insert(0,str(root/'tools/task0032'))
    el=module('tool_motion_energy',root/'tools/task0032/current-direct-energy-linked.py')
    from foreground_fixture import prepare_image, ui_layout
    from advance_chain_linked import prepare_chain
    import planner_foreground as snap
    from z_retreat_linked import retreat_arguments
    input_files=list((root/'tools/task0032').glob('*.py'))
    input_files+=list((root/'tools/avr-motion-diagnostics').glob('*.py'))
    input_files+=[root/'Repetier'/n for n in ('Extruder.cpp','Extruder.h','Printer.h',
        'Motion.cpp','MotionPlanner.cpp','StepExecutor.cpp','PreparedDirectProfile.h','DirectPosition.h',
        'EepromZoneValidation.h','ExtrusionCompensation.h','Ui.h','HeatBedScan.cpp','ZOffsetScan.cpp','RF.cpp')]
    inputs={str(path.relative_to(root)):sha(path.read_bytes()) for path in input_files}
    summary=json.loads((evidence/'summary.json').read_text())
    assert not summary['failures'] and summary['build_profile']=='standard-recovery'
    assert set(summary['targets'])==set(BOARDS)
    candidate=summary['sha']
    assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip()==candidate
    rows=[];reset=[];images={}
    wake=[]
    retreats={}
    with tempfile.TemporaryDirectory(prefix='tool-motion-avr-') as td:
        archive=Path(td)/'firmware.zip'
        with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED) as z:
            for board in BOARDS:
                for name in ('symbols.txt','disassembly.txt','build/Repetier.ino.hex'):
                    z.write(evidence/board/name,board+'/'+name)
        for board in BOARDS:
            elf=evidence/board/'build/Repetier.ino.elf'
            assert sha(elf.read_bytes())==summary['targets'][board]['elf_sha256']
            for name in ('ExtrusionCompensation.h','Ui.h'):
                header=(evidence/board/'build/sketch'/name).read_bytes()
                if header.startswith(b'#line 1 "'):
                    directive,header=header.split(b'\n',1)
                    assert directive.endswith(('/Repetier/'+name+'"').encode())
                assert header==(root/'Repetier'/name).read_bytes(),(board,name)
            layout=el.original_layout(elf,{**LAYOUT,'UIDisplay':ui_layout(board)})
            mod=el.load_interpreter(evidence)
            img=prepare_image(mod,mod.Image(archive,board))
            assert img.sizes[CACHE]==4
            listing=(evidence/board/'disassembly.txt').read_bytes()
            retreats[board]=retreat_arguments(mod,img,listing.decode('utf-8'))
            images[board]=dict(elfSha256=sha(elf.read_bytes()),layout=layout,cacheSymbol=CACHE,
                symbolsSha256=sha((evidence/board/'symbols.txt').read_bytes()),
                disassemblySha256=sha(listing))
            for feed,jerk in ((1.,1.),(.75,.1)):
                rows.append(run_direct(mod,img,snap,prepare_chain,0,feed,jerk))
            tool_count, remainder = divmod(img.sizes['extruder'], LAYOUT['Extruder'][0])
            assert remainder == 0 and tool_count == (2 if board in ('RF2000', 'RF2000v2') else 1), board
            if tool_count == 2:
                rows.append(run_direct(mod,img,snap,prepare_chain,1,1.,1.))
            for tool in range(tool_count):
                wake.append(pressure_only_wake(mod,img,snap,prepare_chain,tool))
            reset.append(run_reset(mod,img,snap,prepare_chain))
            print(board,len([r for r in rows if r['board']==board]),
                  'real tool/Direct starts, first-step cancellations, reset and four Z withdrawal calls PASS',flush=True)
    assert inputs=={str(path.relative_to(root)):sha(path.read_bytes()) for path in input_files}
    result=dict(scope=__doc__,candidate_sha=candidate,sourceSha256=inputs,
                images=images,directCases=rows,resetCases=reset,pressureOnlyWakeCases=wake,
                zWithdrawalArguments=retreats,releaseProof=False)
    a.out.write_text(json.dumps(result,indent=2)+'\n')
    print('Tool-motion linked regression: elapsed_seconds=%.3f' % (time.perf_counter()-started),flush=True)


if __name__=='__main__':
    main()

