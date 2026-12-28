"""X44 host comparison of staged and steady-run bonuses. CHECKOUT_1b16d032 ZIP_2995."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import sys
from unittest.mock import patch
from solo_rise_control import solo, reserve, standard, extended, FEEDS, summarize


OLD='        if (queued>=MoveQueue::capacity-8) limit+=limit/8;'
TIERS='        if (queued>=MoveQueue::capacity-8) limit+=queued>=MoveQueue::capacity-2 ? limit/8 : limit/16;'
STEADY='        if (queued>=MoveQueue::capacity-8) limit+=stable>=MoveQueue::capacity && limit>=128 ? limit/16 : limit/8;'
FIELD='    uint8_t axis, count;'
LEARN='    const uint32_t age=now-supply.windowStart;'
EXTRA="""
    if (!supply.active(motor,age) || n+1<supply.last || n>supply.last+1U)
        supply.stable=1;
    else if (supply.stable<MoveQueue::capacity)
        ++supply.stable;
    supply.last=uint8_t(n);"""


def edit(text,policy):
    replace=solo.study.replace
    if policy=='tiers':
        return replace(text,OLD,TIERS)
    if policy=='stable':
        text=replace(text,FIELD,FIELD+'\n    uint8_t last, stable;')
        text=replace(text,LEARN,LEARN+EXTRA)
        return replace(text,OLD,STEADY)
    assert policy=='reference'
    return text


def variant(text,policy):
    return standard(edit(text,policy),'reference')


def run(root,archive,policies,full):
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
        for policy in ('reference',*policies):
            with redirect_stdout(StringIO()):
                record=reserve.run(root,policy,True,full)
            if policy=='reference':
                ref=record
                print('HOST',len(ref),flush=True)
                continue
            assert list(ref)==list(record)
            assert all(ref[k][:3]==record[k][:3] for k in ref)
            print('TRIAL',policy,flush=True)
            plain=[k for k in record if not isinstance(k[0],str)]
            summarize('plain',plain,ref,record)
            for k,_ in mixed[::len(FEEDS)]:
                cases=[(*k[:-1],f) for f in FEEDS]
                summarize(k[0],cases,ref,record)
                print('F5880',k[0],ref[k][1:],record[k][1:])
                print('extra reverse',k[0],[c[-1] for c in cases if record[c][3]>ref[c][3]])
                print('extra stops',k[0],[c[-1] for c in cases if record[c][5]>ref[c][5]],flush=True)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]),('tiers','stable'),True)
