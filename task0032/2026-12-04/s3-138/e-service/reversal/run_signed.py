"""Replay eight original print, coast, retract, travel, and restart frames."""
import argparse
import json
import hashlib
import math
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile


def f32(x):
    return struct.unpack('<f',struct.pack('<f',x))[0]


def carry(source,first):
    raw=source.read_bytes()
    assert hashlib.sha256(raw).hexdigest()=='6b78cdcd48d4af3a3ea9d71225803a91c906d0b6210e2a3584748e5af95fa326'
    e=r=0.
    for line in raw.splitlines()[:first-1]:
        w=line.partition(b';')[0].split()
        if not w or w[0] not in (b'G92',b'G1'): continue
        target=next((f32(float(t[1:])) for t in w[1:] if t[:1]==b'E'),e)
        if w[0]==b'G1':
            d=f32(f32(target-e)*280)
            integer=math.floor(d+.5) if d>=0 else math.ceil(d-.5)
            r=f32(f32(d-integer)+r)
            if r>=.5: r=f32(r-1)
            elif r<-.5: r=f32(r+1)
        e=target
    return r


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('driver','fixture','archive','source','output'):
        p.add_argument(name,type=Path)
    p.add_argument('--first',type=int,choices=(27368,48950,87509),required=True)
    p.add_argument('--all-occupancies',action='store_true')
    p.add_argument('--advance',type=int,choices=(0,35),default=35)
    a=p.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        tmp=Path(folder)
        for name in ('replay.py','cost_partition.py','credit_sender.py'):
            shutil.copy(a.driver.with_name(name),tmp/name)
        subprocess.run(['patch','-s','-p1','-i',str(Path(__file__).resolve().with_name('signed-replay.patch'))],cwd=tmp,check=True)
        if a.all_occupancies:
            shutil.copy(Path(__file__).resolve().parent.parent/'occupancies.py',tmp/'occupancies.py')
            script=tmp/'replay.py'
            body=script.read_text()
            hook='    queue_writes=[]'
            output='    out.write_text(json.dumps(result,indent=2)'
            assert body.count(hook)==body.count(output)==1
            body=body.replace(hook,'    from occupancies import install\n    profiles_by_occupancy=install(fg,c,mod,image)\n'+hook)
            body=body.replace(output,"    assert len(profiles_by_occupancy)==len(moves)\n    out.with_suffix('.occ.json').write_text(json.dumps(profiles_by_occupancy))\n"+output)
            script.write_text(body)
        subprocess.run([sys.executable,'-B',str(tmp/'replay.py'),str(a.fixture.resolve()),
                        str(a.archive.resolve()),str(a.output.resolve()),'--count','8','--advance',str(a.advance),
                        '--powered','--slice',str(a.source.resolve()),'--first',str(a.first),'--format','binary-v2',
                        '--carry',str(carry(a.source,a.first))],check=True)


if __name__=='__main__':
    main()
