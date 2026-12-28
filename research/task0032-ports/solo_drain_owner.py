"""Cross-check pause and resume with the original dual-tool owner fixture."""
from pathlib import Path
import subprocess
import sys
import tempfile
from solo_drain_host import activated,solo


def run(root,archive):
    solo.verify(root,archive)
    with activated(root,'latch') as changed,tempfile.TemporaryDirectory() as work:
        tmp=Path(work)
        for folder in ('research','Repetier'):
            (tmp/folder).symlink_to(changed/folder)
        runner=tmp/'tests/start-line-motion.py'
        runner.parent.mkdir()
        for path in (root/'tests').iterdir():
            if path.name==runner.name:
                runner.write_bytes(path.read_bytes())
            else:
                (runner.parent/path.name).symlink_to(path)
        assert (runner.parent.parent/'Repetier/StepExecutor.cpp').resolve()==changed/'Repetier/StepExecutor.cpp'
        subprocess.run([sys.executable,'-B',runner],check=True)
    print('dual-tool pause/owner control, releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit('Supply clean-source-at-1b16d032 and 2995.zip')
    run(*(Path(x).resolve() for x in sys.argv[1:]))
