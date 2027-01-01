"""X44 Single. Retain the complete isolated planner probe from solo_limits.py."""
from argparse import ArgumentParser
from hashlib import sha256
import json
import math
from pathlib import Path
import runpy
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

if not __debug__:
    raise SystemExit('active assertions required')
parser=ArgumentParser(description=__doc__)
parser.add_argument('source',type=Path)
parser.add_argument('ports',type=Path)
parser.add_argument('app',type=Path)
mode=parser.add_mutually_exclusive_group(required=True)
mode.add_argument('--pilot',action='store_true')
mode.add_argument('--pins',nargs=2,metavar=('BUILD','SHA256'))
parser.add_argument('--canonical',nargs=2,metavar=('ARDUINO','SHA256'))
args=parser.parse_args()
root,ports,app=(x.resolve() for x in (args.source,args.ports,args.app))
board='RF2000-X44'
probe=ports/'solo_limits.py'
code=probe.read_bytes()
assert sha256(code).hexdigest()=='0d038d492ae77132235761b096e67b87dbc76907fedbad1c2abc7c75539378a6'
assert app.is_dir()==args.pilot
if args.pilot:
    assert not args.canonical
    pilot=runpy.run_path(str(ports/'parallel/a/verify-crossing.py'))['PILOT']
    for name,pin in pilot.items():
        assert sha256((app/name).read_bytes()).hexdigest()==pin
else:
    build,pin=args.pins
    assert sha256(app.read_bytes()).hexdigest()==pin
    def git(*args):
        return subprocess.check_output(['git','--no-optional-locks',*args],cwd=root,text=True).strip()
    assert git('rev-parse','HEAD')==build
    assert not git('status','--porcelain','--','Repetier','tools')

tools=root/'tools/task0032'
sys.path.insert(0,str(tools))
tm=runpy.run_path(str(tools/'tool-motion-linked.py'))
el=tm['module']('tool_motion_energy',tools/'current-direct-energy-linked.py')
from foreground_fixture import prepare_image,ui_layout
from advance_chain_linked import prepare_chain
import planner_foreground as snap
import printline_layout as pl

headers=['build/sketch/'+n+'.h' for n in ('ExtrusionCompensation','PreparedDirectProfile')]
with TemporaryDirectory() as tmp:
    archive=app
    if args.pilot:
        archive=Path(tmp)/'interpreter.zip'
        with ZipFile(archive,'w') as z:
            for name in [*pilot,*headers]:
                z.write(app/name,board+'/'+name)
    with ZipFile(archive) as z:
        assert len(z.namelist())==len(set(z.namelist()))
        if args.canonical:
            path,digest=args.canonical
            assert digest!=pin and sha256(Path(path).read_bytes()).hexdigest()==digest
            deps=json.loads(z.read(board+'/native-input-audit.json'))['dependencies']
            pair=json.loads(z.read('build-comparison.json'))
            assert pair['testedMerge']==build and pair['arduinoSha256']==digest
            assert pair['boards'][board]['allDifferencesResolved']
            with ZipFile(path) as a:
                other=json.loads(a.read('summary.json'))
                assert other['sha']==build and not other['failures']
                assert a.read(board+'/symbols.txt')==z.read(board+'/symbols.txt')
                for name in headers:
                    a.extract(board+'/'+name,tmp)
        for name in headers:
            if not args.canonical:
                z.extract(board+'/'+name,tmp)
            h=Path(tmp)/board/name
            line,data=h.read_bytes().split(b'\n',1)
            assert line.startswith(b'#line 1 ') and data==(root/'Repetier'/h.name).read_bytes()
            if args.canonical:
                assert [v for k,v in deps.items() if k.endswith('/Repetier/'+h.name)]==[sha256(data).hexdigest()]
        p=Path(z.extract(board+'/build/Repetier.ino.elf',tmp))
        if not args.pilot:
            status=json.loads(z.read('summary.json'))
            assert not status['failures'] and status['sha']==build
            assert sha256(p.read_bytes()).hexdigest()==status['targets'][board]['elf_sha256']
        el.original_layout(p,{**tm['LAYOUT'],'UIDisplay':ui_layout(board)})
        with patch.object(el.sl.lt,'BOARDS',(board,)):
            mod=el.load_interpreter(Path(tmp))
        img=prepare_image(mod,mod.Image(archive,board))

# Preserve every assertion and operation from the first float helper onwards.
start=code.index(b'def f(x):')
exec(compile(b'\n'*code[:start].count(b'\n')+code[start:],str(probe),'exec'))
