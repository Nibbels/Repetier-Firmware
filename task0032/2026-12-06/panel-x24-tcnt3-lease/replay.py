"""Reproduce the selected #2002 local exact-image replay.

Copy into tools/task0032 of checkout 9332cf80. Invoke with:
python tools/task0032/replay.py BOARD /absolute/path/artifact.zip /absolute/path/extracted /absolute/path/output
Use Python 3 and the original canonical archive/report members.
"""
import sys,hashlib,importlib.util,json
from pathlib import Path
HERE=Path(__file__).parent.resolve()
ROOT=HERE.parents[1]
board=sys.argv[1]
archive=Path(sys.argv[2]).resolve()
EV=Path(sys.argv[3]).resolve()
output=Path(sys.argv[4]).resolve()
output.mkdir(parents=True,exist_ok=True)
assert hashlib.sha256(archive.read_bytes()).hexdigest()=='8a552c61339495edbe8f65cdf723f0a6d60ab5801a0572dc1bb0c9bc451082c9'
summary=json.loads((EV/'summary.json').read_text())
assert not summary['failures'] and summary['sha']=='b4bb7f0e9149d5e1ca56dc92e85f212a9b5bdffa'
elffile=EV/board/'build/Repetier.ino.elf'
sha=hashlib.sha256(elffile.read_bytes()).hexdigest()
assert sha==summary['targets'][board]['elf_sha256']
for p in (EV/board/'build/sketch').rglob('*'):
    if p.is_file() and p.suffix in ('.h','.cpp','.c','.S'):
        f=ROOT/'Repetier'/p.relative_to(EV/board/'build/sketch')
        if f.is_file():
            x=p.read_bytes();s=f.read_bytes()
            assert x==s or (x.startswith(b'#line 1 "') and x.split(b'\n',1)[1]==s),p
irq=json.loads((EV/'task0032/irq-cpu.json').read_text())
tr=json.loads((EV/'task0032/linked-transport.json').read_text())
assert irq['testedMerge']==tr['candidate_sha']==summary['sha']
assert irq['boards'][board]['17']['conditionalOwnCpuBudget']['elfSha256']==tr['boards'][board]['elf_sha256']==sha
spec=importlib.util.spec_from_file_location('debt',HERE/'advance-debt-linked.py')
d=importlib.util.module_from_spec(spec);spec.loader.exec_module(d)
el=d.load_energy();mod=el.load_interpreter(EV)
from foreground_fixture import required_layout
from dms_foreground import required_layout as dms_layout
from command_foreground import required_layout as command_layout
from planner_foreground import required_layout as planner_layout
el.original_layout(elffile,{**required_layout(board),**dms_layout(),**command_layout(),**planner_layout()})
img=mod.Image(archive,board)
for name in ('replay_joint_peripherals','replay_joint_foreground','replay_joint_dms','replay_joint_tx','replay_joint_commands','replay_joint_planner','replay_joint_planner_extrusion'):
    rows=getattr(d,name)(mod,img,irq['boards'][board],tr['boards'][board])
    (output/(board+'.'+name+'.json')).write_text(json.dumps(rows,indent=2))
    print(board,name,len(rows),'PASS',flush=True)
if board=='RF2000v2':
    rows=d.replay_reset_start(mod,img)
    (output/(board+'.reset.json')).write_text(json.dumps(rows,indent=2))
    print(board,'reset',len(rows),'PASS',flush=True)
