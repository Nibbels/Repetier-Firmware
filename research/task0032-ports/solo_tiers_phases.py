"""X44 F5880 host replays of 64 supply phases. CHECKOUT_1b16d032 ZIP_2995."""
from itertools import product
from pathlib import Path
import sys
from unittest.mock import patch
import solo_tiers_blocks as blocks

trial=blocks.trial
WIDTHS=tuple(sorted(set(range(1,41)).union(blocks.WIDTHS)))
CASES=tuple(product(WIDTHS,(150000,275000),range(64)))


def probe(root,cases):
    with patch.object(blocks,'WIDTHS',()),patch.object(blocks,'CASES',cases):
        base=blocks.probe(root,'reference')[0]
        print('REFERENCE',len(base),flush=True)
        record,hits=blocks.probe(root,'cadence')
    assert all(base[k][:3]==record[k][:3] for k in cases)
    assert all(hits[k] or base[k]==record[k] for k in cases)
    return base,record,hits


def report(label,cases,base,record,hits):
    changed=[k for k in cases if record[k]!=base[k]]
    active=[k for k in cases if hits[k]]
    stats=trial.score(cases,base,record)
    print(label,len(cases),len(active),len(changed),stats,flush=True)
    for j in range(3,8):
        bad=[k for k in cases if record[k][j]>base[k][j]]
        if bad:
            k=bad[0]
            print('FIRST',j,k,base[k],record[k],hits[k][:2])
    return stats


def run(root,archive):
    trial.solo.verify(root,archive)
    sys.path.insert(0,str(root/'research/task0044-lookahead'))
    base,record,hits=probe(root,CASES)
    assert len(CASES)==6272 and sum(bool(hits[k]) for k in CASES)==237
    assert sum(base[k]!=record[k] for k in CASES)==197
    assert report('all',CASES,base,record,hits)==((1,3),(0,0),(0,2),(0,87),(149,48))
    k=(80,150000,15)
    assert base[k][3:6]==(38,1,7) and record[k][3:6]==(39,1,7)
    assert hits[k]==[(32,31,3581)]
    for pause in (150000,275000):
        group=[k for k in CASES if k[1]==pause]
        expected={150000:((1,3),(0,0),(0,2),(0,33),(81,23)),
                  275000:((0,0),(0,0),(0,0),(0,54),(68,25))}
        assert report(pause,group,base,record,hits)==expected[pause]
    for width in WIDTHS:
        group=[k for k in CASES if k[0]==width]
        report(width,group,base,record,hits)
        if width<40:
            assert not any(hits[k] for k in group)
    print('releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
