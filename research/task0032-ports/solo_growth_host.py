"""Reproduce the exact growth and xygrowth variants in the existing host replay."""
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

import solo_growth_build as build
import solo_reserve as reserve

original=reserve.variant
replace=reserve.study.replace


def variant(text,policy):
    text=original(text,'reference')
    if policy=='reference':
        return text
    assert policy in ('growth','xygrowth')
    # Observe the true arm only. No simulated clock charge for the host log.
    return replace(text,'''if (queued>=reserveDepth && queued==initial+count && fall>rate/8)
            return withReserve(rate);''','''if (queued>=reserveDepth && queued==initial+count && fall>rate/8) {
            std::printf("limited %u %u %u %u\\n",unsigned(queued),unsigned(count),unsigned(rate),unsigned(sample));
            return withReserve(rate);
        }''')


def run(root,policy,solo):
    import trace_replay as trace
    replay=trace.replay
    hits=[]
    def record(*args,**kwargs):
        text=replay(*args,**kwargs)
        hits.extend(tuple(map(int,line.split()[1:])) for line in text.splitlines() if line.startswith('limited '))
        return text
    with patch.object(reserve,'variant',variant),patch.object(trace,'replay',record):
        rows=reserve.run(root,policy,solo,True)
    print(policy,'solo' if solo else 'control',len(rows),'hits',len(hits),hits[:2],flush=True)
    assert not hits and len(rows)==(1143 if solo else 9)
    return rows


def replays(root):
    sys.path.insert(0,str(root/'research/task0044-lookahead'))
    base={mode:run(root,'reference',mode) for mode in (False,True)}
    expected=build.change((root/'Repetier/MotionPlanner.cpp').read_text(),'growth')
    for policy in ('growth','xygrowth'):
        with tempfile.TemporaryDirectory() as work:
            tree=Path(work)/'candidate'
            build.generate(root,tree,1,policy)
            assert (tree/'Repetier/MotionPlanner.cpp').read_text()==expected
            for name in ('tests','research'):
                (tree/name).symlink_to(root/name)
            for mode in (False,True):
                assert run(tree,policy,mode)==base[mode]
    print('All eight host fields match on each of 1152 cases per variant.',flush=True)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit('Supply clean #2995 root and official #2995 ZIP')
    root,archive=(Path(s).resolve() for s in sys.argv[1:])
    reserve.solo.verify(root,archive)
    replays(root)
