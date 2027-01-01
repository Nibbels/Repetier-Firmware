"""Compile the arithmetic check with the original X44 sketch headers from an exact Arduino ZIP."""
from hashlib import file_digest
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from .images import PINS, SOURCE


def check(path, number=3000):
    if number==3000:
        digest,source,flags=PINS[3000][0],SOURCE,[]
    elif number==3002:
        from . import deposition as d
        digest,source,flags=d.ZIP[3002],d.SOURCE,['-DDEPOSITION_ONLY']
    else:
        raise ValueError(number)
    if not __debug__:
        raise RuntimeError('Assertions required')
    headers = ('CartesianPlanner MoveTarget StepExecutor PreparedQueuedProfile PreparedDirectProfile '
               'StopTailEnergy MotionNumericDomain ExtrusionPlanner ExtrusionCompensation '
               'PrintLayers BedCompensation').split()
    with Path(path).open('rb') as f, TemporaryDirectory() as work:
        assert file_digest(f,'sha256').hexdigest()==digest
        with ZipFile(f) as z:
            assert json.loads(z.read('summary.json'))['sha']==source
            for name in headers:
                data = z.read('RF2000-X44/build/sketch/'+name+'.h')
                (Path(work)/(name+'.h')).write_bytes(data)
        exe = Path(work)/'contour'
        subprocess.run(['g++','-std=c++17','-O2','-Wall','-Wextra','-Werror','-ffp-contract=off',
                        '-fno-access-control',*flags,'-I',work,Path(__file__).with_suffix('.cpp'),'-o',exe],check=True)
        subprocess.run([exe],check=True)


if __name__=='__main__':
    check(sys.argv[1],int(sys.argv[2]) if len(sys.argv)>2 else 3000)
