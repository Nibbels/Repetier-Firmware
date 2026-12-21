"""Inject seven independent errors into task0032-adjustable-time.py.

Pass the same checkout as for the successful run. Each variant must reach
a failed C++ assertion in the suffix fixture. A compiler failure, timeout
or other failure never counts. Linux fixture only, no firmware changes.
"""
from pathlib import Path
import os
import resource
import subprocess
import sys
import tempfile


ERRORS = (
    ('protected','age[3]+2<=q.count()','age[3]+1<=q.count()'),
    ('repeat','if (d && !repeat) ++d;', '(void)repeat; if (d) ++d;'),
    ('barrier','clearHistory();\n        assert(!check());','assert(!check());'),
    ('expiry','if (d>MoveQueue::capacity-2) d=0;','if (d>MoveQueue::capacity-2) d=1;'),
    ('join','if (!joined) clear();\n        const uint8_t add', '(void)joined;\n        const uint8_t add'),
    ('group','ready=open;','ready=1;'),
    ('arithmetic','if (n>(v>>5)) return 4;', 'if (n>=(v>>5)) return 4;'),
)


def check(root):
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    original=Path(__file__).with_name('task0032-adjustable-time.py').read_text()
    with tempfile.TemporaryDirectory() as work:
        for name,old,new in ERRORS:
            assert original.count(old)==1
            invalid=Path(work)/(name+'.py')
            invalid.write_text(original.replace(old,new))
            run=subprocess.run([sys.executable,'-B',invalid,root],capture_output=True,
                               text=True,cwd=work,timeout=90,env={**os.environ,'LC_ALL':'C'})
            assert run.returncode and 'SIGABRT' in run.stderr, run.stderr
            line=run.stderr.splitlines()[0]
            assert 'SuffixTest::' in line and 'Assertion' in line and 'failed.' in line, line
            print(name,'rejected',flush=True)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=2:
        raise SystemExit(__doc__)
    check(Path(sys.argv[1]).resolve())
