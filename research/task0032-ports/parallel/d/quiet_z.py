"""Check Z time accounting against the original headers on both firmware revisions."""
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZipFile

from parallel.d import current, first_e


def check(source,old,*images):
    current.bind(images)
    fw = Path(source).resolve()/'Repetier'
    assert sha256(Path(old).read_bytes()).hexdigest()==first_e.PINS[0]
    with ZipFile(old) as a, ZipFile(images[0]) as b:
        for name in ('ZMotion.cpp','ZMotion.h','CmpCadence.h','ComparePhaseClock.h',
                     'HAL.cpp','StepExecutor.cpp'):
            path = first_e.BOARD+'/build/sketch/'+name
            before,after = [z.read(path).split(b'\n',1)[1] for z in (a,b)]
            assert after==(fw/name).read_bytes()
            if name=='StepExecutor.cpp':
                def owner(code):
                    return code.split(b'void StepExecutor::stepSlowedZCompensation()')[1].split(b'\n}')[0]
                assert owner(before)==owner(after) and b'stepCorrection()' in owner(after)
            else:
                assert before==after
    with tempfile.TemporaryDirectory() as work:
        out = Path(work)/'quiet'
        cpp = Path(__file__).with_suffix('.cpp')
        subprocess.run(['g++','-std=c++11','-O2','-Wall','-Wextra','-Werror',
                        '-fsanitize=undefined','-fno-sanitize-recover=all','-I',fw,cpp,
                        '-o',out],check=True)
        subprocess.run([out],check=True)


if __name__ == '__main__':
    check(*sys.argv[1:])
