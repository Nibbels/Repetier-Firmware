"""X44 host comparison of deep-queue allowance caps. Supply 1b16d032 and #2995."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import sys
from unittest.mock import patch
from solo_margin_build import SCALES, edit
from solo_rise_control import solo, reserve, standard, extended, FEEDS, summarize


def variant(text,policy):
    if policy!='reference':
        text=edit(text,policy)
    return standard(text,'reference')


def run(root,archive):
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
    with patch.object(reserve,'variant',variant),patch.object(replay,'timed_path',timed), \
         patch.object(solo,'MIXED',mixed),patch.object(reserve,'GRID',reserve.GRID+extra):
        for policy in ('reference',*SCALES):
            with redirect_stdout(StringIO()):
                record=reserve.run(root,policy,True,True)
            assert len(record)==2596
            if policy=='reference':
                ref=record
                continue
            assert list(ref)==list(record)
            assert all(ref[k][:3]==record[k][:3] for k in ref)
            print('ALLOWANCE',policy,flush=True)
            plain=[k for k in record if not isinstance(k[0],str)]
            assert len(plain)==2440
            assert all(ref[k][3:6]==record[k][3:6] for k in plain)
            assert all(record[k][4]<=ref[k][4] for k in record)
            summarize('plain',plain,ref,record)
            for k,_ in mixed[::len(FEEDS)]:
                cases=[(*k[:-1],f) for f in FEEDS]
                def changes(j):
                    return (sum(record[c][j]>ref[c][j] for c in cases),
                            sum(record[c][j]<ref[c][j] for c in cases))
                assert len(cases)==52
                if k[0]=='blocks':
                    assert changes(3)=={8:(11,10),12:(12,10),16:(36,0)}[policy]
                    assert changes(4)==(0,10)
                    assert changes(5)==({8:4,12:5,16:20}[policy],6)
                    assert ref[k][3:6]==(30,1,5)
                    assert record[k][3:6]==(31,1,5 if policy==12 else 6)
                else:
                    assert changes(3)==(0,52 if k[0]=='short' else 0)
                    assert changes(4)==changes(5)==(0,0)
                summarize(k[0],cases,ref,record)
                print('F5880',k[0],ref[k][1:],record[k][1:])
                print('extra reverse',k[0],[c[-1] for c in cases if record[c][3]>ref[c][3]])


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
