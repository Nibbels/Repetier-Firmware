"""Six timed X44 host paths exclude each positive byte in one target family."""
from itertools import product
from pathlib import Path
import sys
from unittest.mock import patch
import solo_drain_host as host
from solo_drain_profile import path,blocks

EXPECTED={
    (125,108):((26,64),(211,255)),
    (150,88):((1,41),),
    (200,66):((31,153),),
    (215,66):((107,174),),
    (250,66):((175,201),),
    (275,66):((196,219),),
}
AMOUNTS=tuple(range(256))
CASES=tuple((ms,i,k) for (ms,i),k in product(EXPECTED,AMOUNTS))


def schedule(ms,i,k):
    words=path(4500,5000,ms*1000,i).split()
    assert words[7:10]==['0','0','0']
    # Unused interval field on a timed path. The 255 waits are explicit.
    words[7]=str(k)
    return ' '.join(words)+'\n'


def run(root,archive):
    host.solo.verify(root,archive)
    sys.path.insert(0,str(root/'research/task0044-lookahead'))
    import trace_replay as trace
    execute=trace.replay
    patcher=host.edit

    def change(text,policy):
        text=patcher(text,policy)
        decl='static bool queuedOnRamp;'
        assert text.count(decl)==text.count('(maximum>>8)*32U')==1
        return text.replace(decl,decl+'\nstatic unsigned activationAmount;').replace(
            '(maximum>>8)*32U','(maximum>>8)*activationAmount')

    def test(*args,**kwargs):
        p=trace.HERE/'trace_replay.inc'
        assert trace.HERE==trace.ROOT and not p.is_symlink() and root not in p.resolve().parents
        t=p.read_text()
        line='    const bool timedPath=paced && !burst;'
        assert t.count(line)==1 and t.count('if (timedPath) assert(std::scanf("%u",&delay)==1);')==1
        p.write_text(t.replace(line,line+'\n    assert(timedPath && interval<=255); activationAmount=interval;'))
        return execute(*args,**kwargs)

    controls=tuple((ms,i,0) for ms,i in EXPECTED)
    with patch.object(blocks,'WIDTHS',()),patch.object(blocks,'path',schedule):
        with patch.object(blocks,'CASES',controls):
            ref=blocks.probe(root,'reference')[0]
            with host.activated(root,'latch') as changed:
                fixed=blocks.probe(changed,'reference')[0]
        with patch.object(blocks,'CASES',CASES),patch.object(host,'edit',change), \
             host.activated(root,'flow') as changed,patch.object(trace,'replay',test):
            records=blocks.probe(changed,'reference')[0]
    assert len(records)==1536 and all(r[:3]==(14939,9295,1068) for r in records.values())
    rejected=set()
    for (ms,i),ranges in EXPECTED.items():
        base=ref[ms,i,0]
        assert records[ms,i,0]==base
        assert records[ms,i,32]==fixed[ms,i,0]
        bad={k for k in AMOUNTS if records[ms,i,k][3]>base[3]}
        assert bad=={k for lo,hi in ranges for k in range(lo,hi+1)}
        rejected.update(bad)
        print(ms,i,'reverse',base[3],'extra for',ranges,flush=True)
    assert rejected==set(range(1,256))
    print('Every positive byte has a reversal counterexample, releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit('Supply clean-source-at-1b16d032 and 2995.zip')
    run(*(Path(x).resolve() for x in sys.argv[1:]))
