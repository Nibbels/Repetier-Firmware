"""Check the stock calibration and selectable resolutions on all four linked AVR images."""
import argparse
from fractions import Fraction
from planner_fixture import measure as measure_profile
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile
import zipfile

BOARDS=('RF1000','RF2000','RF2000v2','RF2000-X44')
F_CPU=16000000
TIMER=250000
SELECTABLE=(16,32,64)

def module(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    result=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result

def f32(v):
    return struct.unpack('<f',struct.pack('<f',v))[0]

def digest(blob):
    return sha256(blob).hexdigest()

def source(z,board,repo,name):
    data=z.read(board+'/build/sketch/'+name)
    if data.startswith(b'#line 1 "'):
        directive,data=data.split(b'\n',1)
        assert directive.endswith(('/Repetier/'+name+'"').encode())
    assert data==(repo/'Repetier'/name).read_bytes()
    return data.decode()

def motion_row(density,mm_step,axis_cap,feed):
    assert mm_step==f32(1/density) and density>0 and feed>0
    return dict(stepsPerMm=density,millimetresPerStep=1/density,
                firmwareMillimetresPerStep=mm_step,
                millimetresPerSecondAtOneStepPerSecond=1/density,
                stockConfiguredFeedMmS=feed,stockCommandedStepsPerSecond=feed*density,
                effectivePlannerAxisSettingMmS=axis_cap)

def board_result(board,z,repo,archive,td,mod,base,snap,el,prepare_image,prepare_chain,ui_layout,points):
    summary=json.loads(z.read('summary.json'))
    elf=z.read(board+'/build/Repetier.ino.elf')
    assert digest(elf)==summary['targets'][board]['elf_sha256']
    path=td/board/'build/Repetier.ino.elf'
    path.write_bytes(elf)
    needed={**base.LAYOUT, 'UIDisplay':ui_layout(board),
            'ExtrusionOutput':(17,{'stepInterval_':5,'pendingSteps_':0})}
    layout=el.original_layout(path,needed)
    img=prepare_image(mod,mod.Image(archive,board))
    raw=mod.CPU(img)
    count=img.sizes['extruder']//base.LAYOUT['Extruder'][0]
    assert count in (1,2)
    stock_axis=snap.floats(raw,'Printer::axisStepsPerMM_',3)
    stock_feed=snap.floats(raw,'Printer::maxFeedrate_',3)
    stock_tools=[base.tool_state(raw,t) for t in range(count)]
    names=('Configuration.h','Constants.h','StepExecutor.h','Drv8711.cpp','UiSettings.cpp',
           'Printer.cpp','Printer.h','Extruder.cpp','HAL.h','PhysicalEClock.h','MotionPlanner.cpp','Motion.cpp','MotionNumericDomain.h')
    texts={n:source(z,board,repo,n) for n in names}
    assert re.search(r'^#define RF_MICRO_STEPS_XY\s+32$',texts['Configuration.h'],re.M)
    assert re.search(r'^#define RF_MICRO_STEPS_E\s+32$',texts['Configuration.h'],re.M)
    assert 'constexpr unsigned fixedZMicrosteps = 16;' in texts['Constants.h']
    assert 'INCREMENT_MIN_MAX(mode, 1, 4, 6)' in texts['UiSettings.cpp']
    assert 'extruder[tool].stepsPerMM *= factor;' in texts['UiSettings.cpp']
    assert 'Printer::setStepsPerMm(axis, Printer::stepsPerMm(axis) * factor)' in texts['UiSettings.cpp']
    assert 'if (axis == Z_AXIS)\n        return;' in texts['Drv8711.cpp']
    assert 'minimumStepIntervalTicks = 512' in texts['StepExecutor.h']
    assert 'RMath::max(requestedInterval, int32_t(512))' in texts['MotionPlanner.cpp']
    assert 'stepProfile.vMax = F_CPU / limitInterval;' in texts['MotionPlanner.cpp']
    assert 'result = int32_t(v);' in texts['MotionNumericDomain.h']
    assert 'constexpr uint32_t timerHz=250000;' in texts['PhysicalEClock.h']
    assert 'return (float)F_CPU / TIMER0_PRESCALE;' in texts['HAL.h']

    # Existing stock constructor plus the canonical warm fixture establish viable
    # object, idle E and TX state. Each probe starts afresh; factors are exact
    # powers of two and match the UI's accepted old/new mode ratio. XY and E
    # are independently selectable; their selected densities are written in
    # different owners. Execute all nine pairs for each fitted current tool.
    axis_rows={k:{} for k in ('X','Y','Z')}
    tool_rows={f'E{t}':{} for t in range(count)}
    probes=[]
    profile_rows={}
    for xy in SELECTABLE:
        for e_mode in SELECTABLE:
            for tool in range(count):
                c,init=base.fresh(mod,img,snap,prepare_chain)
                for i in (0,1):
                    snap.fput(c,'Printer::axisStepsPerMM_',f32(stock_axis[i]*(xy/32)),i)
                assert snap.fget(c,'Printer::axisStepsPerMM_',2)==stock_axis[2]
                owner=img.addr('extruder')+base.LAYOUT['Extruder'][0]*tool
                c.symput('Extruder::current',owner,2)
                for t,stock in enumerate(stock_tools):
                    ptr=img.addr('extruder')+base.LAYOUT['Extruder'][0]*t
                    base.fput(c,ptr+9,f32(stock['steps']*(e_mode/32)))
                    assert base.tool_state(c,t)['feed']==stock['feed']
                d=snap.run_call(c,'Printer::updateDerivedParameter()')
                # The XY and E menu settings are separate user operations.
                # Between the two isolated foreground probes, consume any jerk
                # message with actual UDRE vector entries and an available
                # hardware data register. No wire time or concurrency inferred.
                before=snap.tx_state(c)
                assert not before['failed']
                emitted=[]
                while snap.tx_state(c)['head']!=snap.tx_state(c)['tail']:
                    assert len(emitted)<64
                    c.mem[0xc0]=0x20
                    snap.run_call(c,'__vector_26')
                    emitted.append(c.mem[0xc6])
                assert bytes(emitted).hex()==before['payloadHex']
                r=snap.run_call(c,'Extruder::applyCurrentSettings()')
                assert snap.tx_state(c)['failed']==0,(xy,e_mode,tool,snap.tx_state(c))
                axes=snap.floats(c,'Printer::axisStepsPerMM_',4)
                inverse=snap.floats(c,'Printer::axisMMPerSteps_',4)
                caps=snap.floats(c,'Printer::maxFeedrate_',4)
                assert caps[:3]==stock_feed
                assert axes==[f32(stock_axis[0]*xy/32),f32(stock_axis[1]*xy/32),stock_axis[2],f32(stock_tools[tool]['steps']*e_mode/32)]
                for i,k in enumerate(('X','Y','Z')):
                    mode=16 if i==2 else xy
                    row=motion_row(axes[i],inverse[i],caps[i],stock_feed[i])
                    assert axis_rows[k].setdefault(mode,row)==row
                n=c.symget('Printer::extrusionOutput',4,5)
                e=stock_tools[tool]
                ideal=Fraction(TIMER)/(Fraction(e['feed'])*Fraction(axes[3]))
                assert 1<=n<=254 and n>=ideal and n<=ideal+1
                assert caps[3]==min(e['feed'],f32(TIMER/f32(n*axes[3])))
                row=motion_row(axes[3],inverse[3],caps[3],e['feed'])
                row.update(cooldownTimerTicks=n,timerDerivedStepRateHz=TIMER/n,
                           minimumRiseSpacingCpuCycles=64*n+1,
                           cooldownOnlyRiseRateUpperHz=F_CPU/(64*n+1))
                assert tool_rows[f'E{tool}'].setdefault(e_mode,row)==row
                for i,axis_name in enumerate(('X','Y','Z',f'E{tool}')):
                    mode=xy if i<2 else 16 if i==2 else e_mode
                    key=axis_name+'-'+str(mode)
                    if key not in profile_rows:
                        configured=e['feed'] if i==3 else stock_feed[i]
                        ns={1,7,15,16,63,120}
                        if points:
                            bounds=points['boards'][board][key]
                            ns.update((bounds['minIntervalWitness'],bounds['maxIntervalWitness'],(1<<24)+1,(1<<30)+63,(1<<31)-1))
                        profile_rows[key]=[measure_profile(c,snap,i,n,configured) for n in sorted(ns)]
                probes.append(dict(xyMode=xy,eMode=e_mode,currentTool=tool,
                                   deriveEntry=d['entry'],applyEntry=r['entry'],
                                   deriveCycles=d['cycles'],applyCycles=r['cycles'],storedIntervalTicks=n))
    return dict(elfSha256=digest(elf),listingSha256=digest(z.read(board+'/disassembly.txt')),
                hexSha256=digest(z.read(board+'/build/Repetier.ino.hex')),
                symbolsSha256=digest(z.read(board+'/symbols.txt')),stockTools=stock_tools,axis=axis_rows,
                tools=tool_rows,executions=probes,pureAxisProfileSamples=profile_rows,sourceSha256={n:digest(s.encode()) for n,s in texts.items()})

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('archive',type=Path)
    p.add_argument('repo',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--sha',required=True)
    p.add_argument('--digest',required=True)
    p.add_argument('--board',choices=BOARDS)
    p.add_argument('--points',type=Path)
    a=p.parse_args()
    assert __debug__ and digest(a.archive.read_bytes())==a.digest
    repo=a.repo.resolve()
    assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip()==a.sha
    scripts=repo/'tools/task0032'
    sys.path.insert(0,str(scripts))
    base=module('domain_tool_motion_linked',scripts/'tool-motion-linked.py')
    el=module('domain_current_direct_energy',scripts/'current-direct-energy-linked.py')
    import planner_foreground as snap
    from foreground_fixture import prepare_image,ui_layout
    from advance_chain_linked import prepare_chain
    with tempfile.TemporaryDirectory() as temp, zipfile.ZipFile(a.archive) as z:
        summary=json.loads(z.read('summary.json'))
        assert summary['sha']==a.sha and not summary['failures']
        assert set(summary['targets'])==set(BOARDS) and summary['build_profile']=='standard-recovery'
        td=Path(temp)
        for board in BOARDS:
            f=td/board/'build/sketch/ExtrusionCompensation.h'
            f.parent.mkdir(parents=True)
            f.write_bytes(z.read(board+'/build/sketch/ExtrusionCompensation.h'))
        mod=el.load_interpreter(td)
        results={}
        points=json.loads(a.points.read_text()) if a.points else None
        if points:
            # Historical counts are test inputs. Re-execute the full geometry on this image.
            assert digest(a.points.read_bytes()) == '2f159f9a3330b635643d07e01d7b625a6cbfc2e7aee4bc0925d68d813dd3b060'
        for board in ((a.board,) if a.board else BOARDS):
            results[board]=board_result(board,z,repo,a.archive,td,mod,base,snap,el,prepare_image,prepare_chain,ui_layout,points)
            print(board,len(results[board]['executions']),flush=True)
    a.out.write_text(json.dumps(dict(sha=a.sha,canonicalZipSha256=a.digest,
                 stockCalibration=True,nominalMinimumPrimaryStepsS=1,
                    witnessInputSha256=digest(a.points.read_bytes()) if points else None,
                 interimRepresentationMaxPrimaryStepsS=31250,minimumRepresentedPeriodCpuCycles=512,
                 jointRateAdmissionProven=False,boards=results),indent=2)+'\n')
if __name__=='__main__':
    main()
