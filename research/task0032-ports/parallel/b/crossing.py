"""Use original X44 sketch headers, no generated code in Git."""
from hashlib import file_digest
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile


def check(path,sha,digest):
    if not __debug__:
        raise RuntimeError('Assertions required')
    with Path(path).open('rb') as f, TemporaryDirectory() as work:
        assert file_digest(f,'sha256').hexdigest()==digest
        with ZipFile(f) as z:
            assert json.loads(z.read('summary.json'))['sha']==sha
            for name in ('ExtrusionCompensation','PrintLayers','BedCompensation'):
                data=z.read('RF2000-X44/build/sketch/'+name+'.h')
                (Path(work)/(name+'.h')).write_bytes(data)
        exe=Path(work)/'crossing'
        subprocess.run(['g++','-std=c++17','-O2','-Wall','-Wextra','-Werror','-ffp-contract=off',
                        '-I',work,Path(__file__).with_suffix('.cpp'),'-o',exe],check=True)
        subprocess.run([exe],check=True)


if __name__=='__main__':
    from . import deposition as d
    check(sys.argv[1],d.SOURCE,d.ZIP[3002])
