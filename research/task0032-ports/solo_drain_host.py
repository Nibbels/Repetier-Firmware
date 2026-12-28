"""Check 2596 #2995 Solo feeds with an activation-time cadence limit."""
from contextlib import contextmanager, redirect_stdout
from io import StringIO
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch
from solo_reserve_host import reserve, solo, extended, FEEDS, summarize
from solo_drain_build import edit


@contextmanager
def activated(root,policy='drain'):
    with tempfile.TemporaryDirectory() as work:
        tmp=Path(work)
        for folder in ('research','tests'):
            (tmp/folder).symlink_to(root/folder)
        (tmp/'Repetier').mkdir()
        for src in (root/'Repetier').iterdir():
            dst=tmp/'Repetier'/src.name
            if src.name=='StepExecutor.cpp':
                dst.write_text(edit(src.read_text(),policy))
            else:
                dst.symlink_to(src)
        yield tmp


def main(root,archive):
    solo.verify(root,archive)
    sys.path.insert(0,str(root/'research/task0044-lookahead'))
    import mixed_refill as replay
    original=replay.timed_path

    def timed(*args):
        *case,f=args
        words=original(*case).split()
        assert len(words)==1289 and words[13::5]==['6000']*256
        words[13::5]=[str(f)]*256
        return ' '.join(words)+'\n'

    extra=extended()
    mixed=tuple(((*k,f),caps) for k,caps in solo.MIXED for f in FEEDS)
    expected={
        'drain':((324,34,416,104),(114,6,65,23)),
        'window':((5,0,9,52),(14,0,7,0)),
        'latch':((5,0,9,0),(0,0,0,0)),
    }
    groups=(reserve.GRID,reserve.PHASES,extra,[k for k,_ in mixed])
    with patch.object(replay,'timed_path',timed),patch.object(solo,'MIXED',mixed), \
         patch.object(reserve,'GRID',reserve.GRID+extra):
        with redirect_stdout(StringIO()):
            ref=reserve.run(root,'reference',True,True)
        assert len(ref)==2596 and sum(map(len,groups))==len(ref)
        for policy in expected:
            with activated(root,policy) as changed,redirect_stdout(StringIO()):
                trial=reserve.run(changed,'reference',True,True)
            assert list(ref)==list(trial) and all(ref[k][:3]==trial[k][:3] for k in ref)
            changed=tuple(sum(ref[k]!=trial[k] for k in g) for g in groups)
            worse=tuple(sum(ref[k][j]<trial[k][j] for k in ref) for j in range(3,7))
            assert (changed,worse)==expected[policy],(policy,changed,worse)
            print(policy,'changed',changed,'worse',worse,flush=True)
            for label,group in zip(('grid','phases','extra','mixed'),groups):
                summarize(label,group,ref,trial)
            if policy=='latch':
                assert all(ref[k][:-1]==trial[k][:-1] for k in ref)
                assert all(ref[k][-1]<=trial[k][-1] for k in ref)
    print('releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit('Supply clean-source-at-1b16d032 and 2995.zip')
    main(*(Path(x).resolve() for x in sys.argv[1:]))
