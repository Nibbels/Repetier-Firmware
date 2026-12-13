"""Host only. Run from a checkout containing the control and the pinned research objects."""
import argparse
import importlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
BASE = 'f1895773b9d61255afc4535dc4945d5165905d59'
HISTORY = '1c7b4e28f69273d0957bdfe7a549e0722177769f'
OLD = 'research/task0044-lookahead'
sys.dont_write_bytecode = True


def once(s, old, new):
    assert s.count(old) == 1, old
    return s.replace(old, new)


def edit(path, old, new):
    path.write_text(once(path.read_text(), old, new))


def sandbox(root, source):
    if source:
        # Alternative for a partial, hash-verified input export.
        for folder in ('Repetier','tests','research'):
            shutil.copytree(source/folder, root/folder)
    else:
        def extract(ref, *paths):
            git = subprocess.Popen(['git','archive',ref,*paths], cwd=HERE, stdout=subprocess.PIPE)
            subprocess.run(['tar','-x','-C',root],stdin=git.stdout,check=True)
            assert git.wait()==0
        extract(BASE,'Repetier','tests','research/task0039/FastRoot98.h')
        extract(HISTORY,*(OLD+'/'+p for p in ('trace_profile.py','trace_replay.py','trace_replay.inc',
                                                 'diagonal_control.py','xy_braking.inc')))
    return root/OLD


def install(root):
    fw = root/'Repetier'
    common, check, edge = (HERE/'mirror.inc').read_text().replace('// -- intent --','// -- edge --').split('// -- edge --')
    # The host-only field travels with its own immutable segment, including
    # queue wrap. Never borrow FLAG_JOIN_FIRST_LAYER or rewrite a published rate.
    edit(fw/'Motion.h', '    struct StepProfile {', '    struct StepProfile {\n        uint16_t mirror;')
    plan = fw/'MotionPlanner.cpp'
    edit(plan,'} supply;', '} supply;\n'+common)
    edit(plan,'    // Queue geometry must describe', '''
    if (ordinaryHost) { assert(!refill); assert(queuedEntries>=MOVE_CACHE_LOW); }
'''+check+'    // Queue geometry must describe')
    edit(plan,'        const float gain = (eSteps / advanceSteps) * scale;','''        // Control 7 only. Apply the existing fractional rule to the raw
        // diagonal increment too, without changing any base step or carry.
        if (studyMode==7 && stepProfile.mirror && draft && eSteps<1.f) {
            const float raw=fabsf(draft->machineMM(axis)-from.machineMM(axis))*Printer::stepsPerMm(axis);
            if (raw>=1.f && fabsf(raw-advanceSteps)<1.f && fabsf(raw-advanceSteps)<=0.125f*raw)
                advanceSteps=raw;
        }
        const float gain = (eSteps / advanceSteps) * scale;''')
    q = fw/'MoveQueue.cpp'
    edit(q,'bool MoveQueue::sameGrid(', 'static int studyMode;\nbool MoveQueue::sameGrid(')
    edit(q,'        a.primaryAxis!=b.primaryAxis ||\n','')
    edit(q,'    if (a.dir!=b.dir &&',edge+'    if (a.dir!=b.dir &&')
    edit(q,'if (i==a.primaryAxis ||', 'if (((swapped || bridge) && i<=Y_AXIS) || i==a.primaryAxis ||')
    edit(q,'        const uint32_t ceiling=HAL::U16SquaredToU32(speed<limit ? speed : limit);',
         '''        uint16_t edge=speed<limit ? speed : limit;
        const auto& b=slot(right);
        const bool mixed=(studyMode==5 || studyMode==7) && a.stepProfile.mirror && b.stepProfile.mirror &&
            ((a.delta[0]==a.delta[1])!=(b.delta[0]==b.delta[1]));
        if (a.primaryAxis!=b.primaryAxis || mixed) {
            if (edge>a.stepProfile.mirror) edge=a.stepProfile.mirror;
            if (edge>b.stepProfile.mirror) edge=b.stepProfile.mirror;
        }
        const uint32_t ceiling=HAL::U16SquaredToU32(edge);''')
    edit(q,'    uint32_t suffix=gridGain(tail);','''    if (studyMode==4 && slot(left).primaryAxis!=tail.primaryAxis) {
        if (count_<5) return;
        uint8_t prior=left;
        previousIndex(prior);
        if (slot(prior).primaryAxis==slot(left).primaryAxis || !sameGrid(slot(prior),slot(left)))
            return;
    }
    uint32_t suffix=gridGain(tail);''')
    edit(q,'        suffix=exit;', '        suffix=exit;\n        right=left;')


def instrument(hist):
    trace=hist/'trace_replay.inc'
    edit(trace,'XAXIS_STEPS_PER_MM,YAXIS_STEPS_PER_MM','XYAXIS_STEPS_PER_MM,XYAXIS_STEPS_PER_MM')
    import re
    pieces=re.split(r'// -- [^\n]+ --', (HERE/'watch.inc').read_text())
    for key, insert in zip(['    primeMotionFixture=true;', '        lastE=c.E;',
                            '                chordX+=dx;', '                    windowLength[retired%8]=length;',
                            '        ++slots;', '    const auto& tool=*Extruder::current;'], pieces, strict=True):
        edit(trace,key,insert+'\n'+key)
    edit(trace,'        primeTimerTick();','''        const auto armedRoot=StepExecutor::stepClocks[FOR_QUEUE].peak;
        primeTimerTick();''')
    edit(trace,'((lastE-e0)*scale[E_AXIS]+carry)','expectedE')
    # Short prefixes have no complete eight-command middle window.
    edit(trace, '        assert(retired==n && !primaryPulses && xyLow<=eightLow+1e-8 &&',
         '''        if (n-2*(n/5)<8) {
            assert(eightHigh==0 && retired==n && !primaryPulses && xyLow<=xyHigh);
            eightLow=0;
        } else assert(retired==n && !primaryPulses && xyLow<=eightLow+1e-8 &&''')
    # Compile through the original trace overlay. Save a private executable for this run.
    edit(hist/'trace_replay.py','        for line in sys.stdin:',"""        import shutil
        shutil.copy(executable, os.environ['MIRROR_EXE'])
        for line in sys.stdin:""")

def build(root):
    # Discard the stock adapter cached before instrumentation.
    importlib.reload(sys.modules['trace_replay'])
    ctrl=importlib.reload(sys.modules['diagonal_control'])
    exe=root/'mirror'
    env={k:v for k,v in os.environ.items() if not k.startswith('RFX_DIAG_')}
    ctrl.replay((),diagonal=True,root=root,env=dict(env,MIRROR_EXE=str(exe)),unpaced=[])
    return ctrl,exe


def main():
    if not __debug__:
        raise SystemExit('Assertions required')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--export',type=Path,help='Preassembled offline source tree (instead of git archive)')
    args=parser.parse_args()
    import cuts
    import measure
    with tempfile.TemporaryDirectory(prefix='rfx-mirror-') as tmp:
        root=Path(tmp)
        hist=sandbox(root,args.export)
        sys.path.insert(0,str(hist))
        ctrl=importlib.import_module('diagonal_control')
        # Separate, unchanged control executable. Only the two historical
        # macro names in the research adapter need the common XY spelling.
        inc=hist/'trace_replay.inc'
        original=inc.read_text()
        edit(inc,'XAXIS_STEPS_PER_MM,YAXIS_STEPS_PER_MM','XYAXIS_STEPS_PER_MM,XYAXIS_STEPS_PER_MM')
        rows=[ctrl.line(i,c) for i,c in enumerate(list(ctrl.cases())[:220])]
        base=ctrl.replay((),diagonal=True,root=root,env=measure.ENV,unpaced=rows).splitlines()
        assert len(base)==220
        inc.write_text(original)
        install(root)
        instrument(hist)
        ctrl,exe=build(root)
        measure.prefixes(exe)
        measure.phase(exe,ctrl,base)
        measure.controls(exe,ctrl)
        cuts.run(root,hist,HERE,once)
    print('All ledger, control and counterexample assertions passed.')


if __name__=='__main__':
    main()
