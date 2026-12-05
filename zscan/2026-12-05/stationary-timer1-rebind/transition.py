#!/usr/bin/env python3
"""Re-run the preserved transition probes/CFG and compose on one exact image."""
import hashlib, json, pathlib, subprocess, sys, zipfile
from run import members
HERE=pathlib.Path(__file__).resolve().parent
ROOT=HERE.parents[2]
ZIP=ROOT/'zscan/2026-12-04/optimizer-pr133/native-preflight/timer1-transition-native.zip'
SHA='404deaaf9af23dec6c11ade0edf1fe4fd91a6698'
BOARDS=('RF1000','RF2000','RF2000v2','RF2000-X44')
def main():
    repo,archive,out,work=map(pathlib.Path,sys.argv[1:])
    sha=subprocess.check_output(['git','-C',str(ROOT),'hash-object',str(ZIP)],text=True).strip()
    assert sha==SHA,sha
    digest=hashlib.sha256(archive.read_bytes()).hexdigest()
    with zipfile.ZipFile(archive) as z:
        commit=json.loads(z.read('summary.json'))['sha']
        for board in BOARDS:
            expected={
                'MoveQueue':{'active_':2232,'count_':2236},
                'PrintLine':{'flags':1,'primaryAxis':2,'dir':3,'delta':4,'stepProfile':68,'stepsRemaining':88,'task':92},
                'StepProfile':{'vStart':82-68,'vEnd':84-68,'vMax':80-68},
                'StepClock':{'peak':8},
                'ZMotion':{'motorSteps_':0,'nominalSteps_':4,'correctionTarget_':12,'appliedCorrection_':16,
                           'scanSteps_':28,'maxSteps_':32,'scanInProgress_':40,'homed_':41},
                'ExtrusionOutput':{'leadSteps_':2},
                'MotorWake':{'awake_':4,'ready_':5},
            }
            actual=members(z.read(board+'/build/Repetier.ino.elf'),expected)
            assert actual==expected,(board,actual,expected)
    work.mkdir(parents=True,exist_ok=True)
    out.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(ZIP) as z:
        manifest=json.loads(z.read('manifest.json'))
        for name in ('artifact.py','scan-transition.py','timer1-cycles.py','pwm-carry.py','compose.py'):
            raw=z.read(name); assert hashlib.sha256(raw).hexdigest()==manifest[name]
            (work/name).write_bytes(raw)
    # The archived symbolic walker specializes raw TIFR3=0 on the
    # healthy path. Do not silently widen this to an arbitrary flag
    # schedule; the full stale-flag binding is still only for idle.
    ident=['--commit',commit,'--sha256',digest]
    for name in ('scan-transition','timer1-cycles'):
        subprocess.run([sys.executable,str(work/(name+'.py')),'--repo',str(repo),
                        '--archive',str(archive),'--out',str(out/(name+'.json')),*ident],check=True)
    with (out/'pwm-carry.json').open('w') as f:
        subprocess.run([sys.executable,str(work/'pwm-carry.py'),str(repo),str(archive),*ident],check=True,stdout=f)
    subprocess.run([sys.executable,str(work/'compose.py'),'--archive',str(archive),
                    '--transition',str(out/'scan-transition.json'),'--timer1',str(out/'timer1-cycles.json'),
                    '--pwm',str(out/'pwm-carry.json'),'--out',str(out/'transition-composition.json'),*ident],check=True)
    print((out/'transition-composition.json').read_text())
if __name__=='__main__':main()
