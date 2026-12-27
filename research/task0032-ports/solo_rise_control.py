"""Cross-check a minimum positive supply update on ordinary, mixed and shifted host inputs."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import sys
from unittest.mock import patch
import solo_reserve as reserve
from solo_reserve_host import extended, FEEDS, summarize
from solo_rise_build import edit
solo=reserve.solo
standard=reserve.variant


def variant(text,policy):
    if policy=='rise':
        text=edit(text)
    else:
        assert policy=='reference'
    return standard(text,'reference')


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
    results=[]
    extra=extended()
    mixed=tuple(((*k,f),caps) for k,caps in solo.MIXED for f in FEEDS)
    with patch.object(reserve,'variant',variant),patch.object(replay,'timed_path',timed), \
         patch.object(solo,'MIXED',mixed),patch.object(reserve,'GRID',reserve.GRID+extra):
        for policy in ('reference','rise'):
            with redirect_stdout(StringIO()):
                record=reserve.run(root,policy,True,True)
            results.append(record)
            print(policy,len(record),flush=True)
    ref,trial=results
    assert len(ref)==2596 and list(ref)==list(trial)
    assert all(ref[k][:3]==trial[k][:3] for k in ref)
    for label,group in [('grid',reserve.GRID),('phases',reserve.PHASES),
                        ('extra',extra),('mixed',[k for k,_ in mixed])]:
        summarize(label,group,ref,trial)
    assert ref==trial
    print('2596 identical host summaries, releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit('Supply clean-source-at-1b16d032 and 2995.zip')
    main(*(Path(x).resolve() for x in sys.argv[1:]))
