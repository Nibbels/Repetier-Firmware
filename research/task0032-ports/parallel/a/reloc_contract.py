"""Bind C's sender, receiver and planner fixtures to the X44 layer revision.

python3 -B reloc_contract.py REPO COMMIT
PYTHONPATH: research/task0032-ports and pinned C directory's grandparent.
"""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

from parallel.c import source_contract as c, recovery_delayed

PARTNER='0aaa5d15ac05b2a8bbeaebefc5b02f2e609b5c9a'
TREES={'Repetier':'dedfdb31f5b44b98f53e3da274f1097d330fe986',
       'tests':'2796384c87c3410c56a81c196c203209cc2d1606'}
SKETCH='c509ca2368de33ab718eb4287502d3a26fee0c6e1e94c6175b43eebb978c703b'
PLANNER='bca745463231a085d2086754bfde4169592bf505659cbe921e6e5e06fb88b284'


def run(repo,rev):
    def git(*args):
        return subprocess.check_output(['git',*args],cwd=repo)

    assert len(rev)==40 and git('rev-parse','--verify',rev+'^{commit}').decode().strip()==rev
    # Compare partner modules, C++ includes and fixtures before using them.
    prefix='research/task0032-ports/parallel/c/'
    folder=Path(c.__file__).resolve().parent
    with ZipFile(BytesIO(git('archive','--format=zip',PARTNER,prefix))) as z:
        names={k[len(prefix):] for k in z.namelist() if k.startswith(prefix) and not k.endswith('/')}
        assert names=={p.name for p in folder.iterdir() if p.is_file()}
        assert all(z.read(prefix+k)==(folder/k).read_bytes() for k in names)
    for k,v in TREES.items():
        assert git('rev-parse',rev+':'+k).decode().strip()==v
    delta=git('diff','--name-only',c.BASE,rev,'--','Repetier','tests/serial-protocol.*',
              'tools/task0032/usart_rx.py','tools/task0032/uart_fifo2.py').decode().splitlines()
    assert delta==['Repetier/'+k for k in ('BedMesh.cpp','ExtrusionCompensation.h','Motion.cpp',
                                          'PrintLayers.h','StepExecutor.cpp')]
    frames=c.windows.profile()
    assert sha256(b''.join(frames.values())).hexdigest()==c.WIRE
    assert [len(frames[n]) for n in range(58,64)]==[7,19,19,19,19,19]
    assert sum(map(len,list(frames.values())[43:48]))==83 and frames[229]==b'N229 M400*46\n'
    print('source',rev,'partner',PARTNER,'wire',c.WIRE,flush=True)
    with TemporaryDirectory() as work, patch.object(c.windows_ack.wait_mesh.sense,'DIGEST',SKETCH), \
            patch.object(c.planner_source,'DIGEST',PLANNER):
        with ZipFile(BytesIO(git('archive','--format=zip',rev,'Repetier'))) as z:
            z.extractall(work)
        root=Path(work)
        assert c.windows_ack.anchors(root)==SKETCH
        text=c.planner_source.fixture(root/'Repetier')
        assert sha256(text.encode()).hexdigest()==c.PLAN
        c.planner_source.run(root)
    with patch.multiple(c.recovery,FW=rev,TREES=TREES):
        for suite in (c.recovery,c.recovery_v2,c.recovery_fault,c.recovery_stream):
            suite.run(repo)
    with patch.object(c,'REVISIONS',{rev:(TREES,SKETCH,PLANNER)}):
        recovery_delayed.run(repo)
    print('shared planner fixture',c.PLAN,'source only, releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit(__doc__)
    run(Path(sys.argv[1]).resolve(),sys.argv[2])
