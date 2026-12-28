"""One delayed G1 after varying the initial and sustained offer intervals.
CHECKOUT_1b16d032 ZIP_2995. Host only, with the original 10 mm lead.
"""
from itertools import product
from pathlib import Path
import sys
from unittest.mock import patch
import solo_tiers_phases as phases

blocks=phases.blocks
WIDTHS=(32,40,48,56,64,96,255)
EARLY=(2500,4000,5000,5500,6000,8000)
LATE=tuple(range(2000,6501,500))
CASES=tuple(product(WIDTHS,(150000,275000),product(EARLY,LATE)))
standard=blocks.path


def shifted(width,pause,intervals):
    a,b=intervals
    words=standard(width,0,0).split()
    assert len(words)==1289
    for i in range(1,256):
        pos=9+5*i
        assert words[pos]==('4000' if i<=16 else '2500')
        words[pos]=str((a if i<=16 else b)+(pause if i==223 else 0))
    return ' '.join(words)+'\n'


def run(root,archive):
    blocks.solo.verify(root,archive)
    sys.path.insert(0,str(root/'research/task0044-lookahead'))
    assert len(CASES)==840
    with patch.object(blocks,'path',shifted):
        base,rows,hits=phases.probe(root,CASES)
    assert phases.report('single',CASES,base,rows,hits)==(
        (66,63),(2,4),(6,21),(61,160),(211,131))
    assert sum(base[k]!=rows[k] for k in CASES)==342
    for width in WIDTHS:
        group=[k for k in CASES if k[0]==width]
        phases.report(width,group,base,rows,hits)
    k=(96,275000,(5500,5000))
    assert base[k][1:]==(7101,815,25,0,3,48338,28948145)
    assert rows[k][1:]==(7101,815,23,1,2,679338,28730785)
    print('DRAIN',k,base[k],rows[k],hits[k][:5])
    k=(64,150000,(2500,5000))
    assert base[k][3:6]==(20,1,2) and rows[k][3:6]==(21,1,4)
    k=(40,150000,(5000,5000))
    assert base[k][3:6]==(18,0,1) and rows[k][3:6]==(19,0,1)
    print('releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
